import logging
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError, version
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .isac import CARRIER_HZ, CfarMode, Modulation, OfdmConfig, ReceiverMode, Window, run_ofdm
from .isac_response import JointResult, OfdmResult, RoadResult, RoadTrajectoryResult
from .ofdm_joint import JointConfig, PointTarget, run_joint
from .road_sensing import RADAR, RoadConfig, VEHICLE_POSITIONS, road_trajectory, run_road_sensing
from .propagation import GRID_STEP_M, MIN_DISTANCE_M, SCENE_HALF_M, LinkResult, coverage_grid, free_space_link
from .rt_lock import rt_lock

HorizontalMeters = Annotated[FiniteFloat, Field(ge=-SCENE_HALF_M, le=SCENE_HALF_M)]
HeightMeters = Annotated[FiniteFloat, Field(ge=0, le=60)]


class Position(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    x: HorizontalMeters
    y: HorizontalMeters
    z: HeightMeters


class TransmitSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tx: Position
    frequency_hz: Annotated[FiniteFloat, Field(gt=0)]
    tx_power_dbm: FiniteFloat


class PropagationRequest(TransmitSettings):
    rx: Position


class CoverageResult(BaseModel):
    height_m: float
    half_extent_m: int
    cell_size_m: int
    received_power_dbm: list[list[float | None]]


class PropagationResult(BaseModel):
    minimum_distance_m: float
    link: LinkResult
    coverage: CoverageResult


class RayTracingSettings(TransmitSettings):
    frequency_hz: Annotated[FiniteFloat, Field(ge=1e9, le=100e9)]
    tx_power_dbm: Annotated[FiniteFloat, Field(ge=-120, le=100)]
    tx_pattern: Literal["iso", "dipole"] = "iso"


class TraceOptions(BaseModel):
    max_depth: Annotated[int, Field(ge=1, le=3)] = 1
    diffraction: bool = False


class RayTracingRequest(RayTracingSettings, TraceOptions):
    rx: Position
    include_channel_metrics: bool = False


class RayPath(BaseModel):
    kind: Literal["Direct", "Reflection", "Diffraction"]
    vertices_m: list[tuple[float, float, float]]
    delay_ns: float
    gain_db: float | None
    cir_real: float
    cir_imag: float


class SolverResult(BaseModel):
    engine: str
    variant: str
    seed: int
    path_samples: int


class ExperimentPoint(SolverResult):
    incoherent_power_dbm: float | None
    paths: list[RayPath]
    coherent_power_dbm: float | None = None
    rms_delay_spread_ns: float | None = None


class RayTracingResult(ExperimentPoint):
    coverage: CoverageResult | None
    map_samples: int


class TrafficRoute(BaseModel):
    id: str
    start_m: Position
    end_m: Position
    default_tx_m: Position
    sample_spacing_m: int
    speed_m_s: int


class TrafficSample(BaseModel):
    distance_m: float
    time_s: float
    position_m: tuple[float, float, float]
    has_los: bool
    first_arrival_ns: float | None
    incoherent_power_dbm: float | None
    paths: list[RayPath]


class TrafficResult(SolverResult):
    route: TrafficRoute
    configuration: RayTracingSettings
    samples: list[TrafficSample]


class ProcessingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    window: Window = "rect"
    interpolate: bool = False
    cfar_mode: CfarMode = "ca"
    modulation: Modulation = "bpsk"
    receiver_mode: ReceiverMode = "zf"


class OfdmRequest(ProcessingRequest):
    range_m: FiniteFloat
    velocity_m_s: FiniteFloat
    subcarriers: Literal[64, 128, 256]
    symbols: Literal[64, 128, 256]
    snr_db: FiniteFloat | None = None
    cfar_enabled: bool = False


class OfdmTargetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    range_m: Annotated[FiniteFloat, Field(ge=1, le=250)]
    velocity_m_s: Annotated[FiniteFloat, Field(ge=-30, le=30)]
    echo_db: Annotated[FiniteFloat, Field(ge=-30, le=0)] = 0


class RtChannelRequest(TraceOptions):
    model_config = ConfigDict(extra="forbid", strict=True)

    tx: Position
    rx: Position
    tx_pattern: Literal["iso", "dipole"] = "iso"


class JointOfdmRequest(ProcessingRequest):
    targets: list[OfdmTargetRequest] = Field(max_length=4)
    echo_snr_db: Annotated[FiniteFloat, Field(ge=-20, le=40)] = -12
    eb_n0_db: Annotated[FiniteFloat, Field(ge=-4, le=10)] | None = 4
    pfa: Annotated[FiniteFloat, Field(ge=0.0001, le=0.01)] = 0.001
    subcarriers: Literal[64, 128, 256] = 128
    symbols: Literal[64, 128, 256] = 256
    seed: Annotated[int, Field(ge=0, le=4294967295)] = 20261203
    rt_channel: RtChannelRequest | None = None


class RoadSensingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sample_index: Annotated[int, Field(ge=0, lt=len(VEHICLE_POSITIONS))] = 14
    echo_snr_db: Annotated[FiniteFloat, Field(ge=-20, le=40)] = -16
    pfa: Annotated[FiniteFloat, Field(ge=0.0001, le=0.01)] = 0.001
    seed: Annotated[int, Field(ge=0, le=4294967295)] = 20261203
    include_mti: bool = False
    clutter_source: Literal["analytic", "rt"] = "analytic"


app = FastAPI(title="RadioTwin-6G", version="7.0.0")
logger = logging.getLogger(__name__)


class Capabilities(BaseModel):
    version: str
    cpu_ready: bool
    rt_available: bool
    sionna_version: str | None
    mitsuba_variant: str | None


@lru_cache(maxsize=1)
def _capabilities() -> Capabilities:
    try:
        sionna_version = version("sionna-rt")
    except PackageNotFoundError:
        sionna_version = None
    rt_available, variant = False, None
    if sionna_version is not None:
        try:
            from .ray_tracing import trace_urban

            probe = trace_urban((-7, 35, 13), (18, 3, 2), 3e9, 30, "iso", include_coverage=False)
            variant = probe["variant"]
            rt_available = bool(probe["paths"])
        except (ImportError, OSError, RuntimeError):
            logger.exception("Sionna RT capability probe failed")
    return Capabilities(version=app.version, cpu_ready=True, rt_available=rt_available,
                        sionna_version=sionna_version, mitsuba_variant=variant)


@app.get("/api/capabilities", response_model=Capabilities)
def capabilities() -> Capabilities:
    with rt_lock:
        return _capabilities()


@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, error: RequestValidationError) -> JSONResponse:
    # Validation errors can contain the original nonfinite float, which JSON cannot encode.
    first_error = error.errors()[0]
    field = ".".join(str(part) for part in first_error["loc"][1:]) or "Request body"
    return JSONResponse(status_code=422, content={"detail": f"{field}: {first_error['msg']}"})


@app.post("/api/isac/ofdm", response_model=OfdmResult)
def estimate_ofdm(inputs: OfdmRequest) -> dict:
    try:
        return run_ofdm(OfdmConfig(**inputs.model_dump()))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/api/isac/ofdm/joint", response_model=JointResult)
def estimate_joint_ofdm(inputs: JointOfdmRequest) -> dict:
    targets = tuple(PointTarget(**target.model_dump()) for target in inputs.targets)
    settings = JointConfig(targets, **inputs.model_dump(exclude={"targets", "rt_channel"}))
    channel = None
    if link := inputs.rt_channel:
        with rt_session():
            from .ray_tracing import trace_urban

            tx = (link.tx.x, link.tx.y, link.tx.z)
            rx = (link.rx.x, link.rx.y, link.rx.z)
            result = trace_urban(tx, rx, CARRIER_HZ, 0, link.tx_pattern, include_coverage=False,
                                 max_depth=link.max_depth, diffraction=link.diffraction, include_channel_metrics=True)
            channel = {key: value for key, value in result.items()
                       if key not in {"coverage", "map_samples", "incoherent_power_dbm"}}
            channel.update(frequency_hz=CARRIER_HZ, tx_m=tx, rx_m=rx, tx_pattern=link.tx_pattern, tx_power_dbm=0.0,
                           max_depth=link.max_depth, diffraction=link.diffraction)
    try:
        return run_joint(settings, rt_channel=channel)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/api/isac/ofdm/road", response_model=RoadResult)
def estimate_road_ofdm(inputs: RoadSensingRequest) -> dict:
    clutter = None
    if inputs.clutter_source == "rt":
        with rt_session():
            from .ray_tracing import incoherent_power_dbm, trace_static_clutter

            clutter = trace_static_clutter(RADAR, CARRIER_HZ)
            gain_db = incoherent_power_dbm(clutter["paths"], 0)
            if gain_db is None:
                raise ValueError("The monostatic RT scene returned no modeled static reflection power.")
            clutter.update(frequency_hz=CARRIER_HZ, amplitude_scale=10 ** (-gain_db / 20))
    return run_road_sensing(RoadConfig(**inputs.model_dump()), rt_clutter=clutter)


@app.get("/api/isac/ofdm/road/trajectory", response_model=RoadTrajectoryResult)
def get_road_trajectory() -> dict:
    return road_trajectory()


@app.post("/api/propagation")
def propagate(inputs: PropagationRequest) -> PropagationResult:
    tx_m = (inputs.tx.x, inputs.tx.y, inputs.tx.z)
    rx_m = (inputs.rx.x, inputs.rx.y, inputs.rx.z)
    try:
        link = free_space_link(tx_m, rx_m, inputs.frequency_hz, inputs.tx_power_dbm)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return PropagationResult(
        minimum_distance_m=MIN_DISTANCE_M,
        link=link,
        coverage=CoverageResult(
            height_m=inputs.rx.z,
            half_extent_m=SCENE_HALF_M,
            cell_size_m=GRID_STEP_M,
            received_power_dbm=coverage_grid(tx_m, inputs.rx.z, inputs.frequency_hz, inputs.tx_power_dbm),
        ),
    )


@contextmanager
def rt_session():
    if not rt_lock.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="The ray tracer is busy. Run the trace again shortly.")
    try:
        yield
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except (ImportError, OSError, RuntimeError) as error:
        logger.exception("Sionna RT could not run")
        raise HTTPException(
            status_code=503, detail="Sionna RT is unavailable. Start the API with the ray-tracing environment and check its logs.",
        ) from error
    finally:
        rt_lock.release()


@app.post("/api/ray-tracing", response_model=RayTracingResult, response_model_exclude_unset=True)
def ray_trace(inputs: RayTracingRequest) -> dict:
    with rt_session():
        from .ray_tracing import trace_urban

        return trace_urban(
            (inputs.tx.x, inputs.tx.y, inputs.tx.z), (inputs.rx.x, inputs.rx.y, inputs.rx.z),
            inputs.frequency_hz, inputs.tx_power_dbm, inputs.tx_pattern,
            max_depth=inputs.max_depth, diffraction=inputs.diffraction,
            include_channel_metrics=inputs.include_channel_metrics,
        )


@app.post("/api/traffic/trace", response_model=TrafficResult)
def traffic_trace(inputs: RayTracingSettings) -> dict:
    with rt_session():
        from .traffic import trace_traffic

        result = trace_traffic(
            (inputs.tx.x, inputs.tx.y, inputs.tx.z),
            inputs.frequency_hz, inputs.tx_power_dbm, inputs.tx_pattern,
        )
        return {**result, "configuration": inputs}


@app.post("/api/experiments/link", response_model=ExperimentPoint, response_model_exclude_unset=True)
def experiment_link(inputs: RayTracingRequest) -> dict:
    with rt_session():
        from .ray_tracing import trace_urban

        return trace_urban(
            (inputs.tx.x, inputs.tx.y, inputs.tx.z), (inputs.rx.x, inputs.rx.y, inputs.rx.z),
            inputs.frequency_hz, inputs.tx_power_dbm, inputs.tx_pattern, include_coverage=False,
            max_depth=inputs.max_depth, diffraction=inputs.diffraction,
            include_channel_metrics=inputs.include_channel_metrics,
        )
