import logging
from contextlib import contextmanager
from threading import Lock
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .isac import OfdmConfig, run_ofdm
from .ofdm_joint import JointConfig, PointTarget, run_joint
from .road_sensing import RoadConfig, VEHICLE_POSITIONS, run_road_sensing
from .propagation import GRID_STEP_M, MIN_DISTANCE_M, SCENE_HALF_M, LinkResult, coverage_grid, free_space_link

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


class RayTracingRequest(RayTracingSettings):
    rx: Position


class RayPath(BaseModel):
    kind: Literal["Direct", "Reflection"]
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


class OfdmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    range_m: FiniteFloat
    velocity_m_s: FiniteFloat
    subcarriers: Literal[64, 128, 256]
    symbols: Literal[64, 128, 256]
    snr_db: FiniteFloat | None = None


class OfdmTargetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    range_m: Annotated[FiniteFloat, Field(ge=1, le=250)]
    velocity_m_s: Annotated[FiniteFloat, Field(ge=-30, le=30)]
    echo_db: Annotated[FiniteFloat, Field(ge=-30, le=0)] = 0


class JointOfdmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    targets: list[OfdmTargetRequest] = Field(max_length=4)
    echo_snr_db: Annotated[FiniteFloat, Field(ge=-20, le=40)] = -12
    eb_n0_db: Annotated[FiniteFloat, Field(ge=-4, le=10)] | None = 4
    pfa: Annotated[FiniteFloat, Field(ge=0.0001, le=0.01)] = 0.001
    subcarriers: Literal[64, 128, 256] = 128
    symbols: Literal[64, 128, 256] = 256
    seed: Annotated[int, Field(ge=0, le=4294967295)] = 20261203


class RoadSensingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sample_index: Annotated[int, Field(ge=0, lt=len(VEHICLE_POSITIONS))] = 14
    echo_snr_db: Annotated[FiniteFloat, Field(ge=-20, le=40)] = -16
    pfa: Annotated[FiniteFloat, Field(ge=0.0001, le=0.01)] = 0.001
    seed: Annotated[int, Field(ge=0, le=4294967295)] = 20261203


app = FastAPI(title="RadioTwin-6G", version="6.0.0")
rt_lock = Lock()
logger = logging.getLogger(__name__)


@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, error: RequestValidationError) -> JSONResponse:
    # Validation errors can contain the original nonfinite float, which JSON cannot encode.
    first_error = error.errors()[0]
    field = ".".join(str(part) for part in first_error["loc"][1:]) or "Request body"
    return JSONResponse(status_code=422, content={"detail": f"{field}: {first_error['msg']}"})


@app.post("/api/isac/ofdm")
def estimate_ofdm(inputs: OfdmRequest) -> dict:
    try:
        return run_ofdm(OfdmConfig(**inputs.model_dump()))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/api/isac/ofdm/joint")
def estimate_joint_ofdm(inputs: JointOfdmRequest) -> dict:
    targets = tuple(PointTarget(**target.model_dump()) for target in inputs.targets)
    return run_joint(JointConfig(targets, **inputs.model_dump(exclude={"targets"})))


@app.post("/api/isac/ofdm/road")
def estimate_road_ofdm(inputs: RoadSensingRequest) -> dict:
    return run_road_sensing(RoadConfig(**inputs.model_dump()))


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


@app.post("/api/ray-tracing", response_model=RayTracingResult)
def ray_trace(inputs: RayTracingRequest) -> dict:
    with rt_session():
        from .ray_tracing import trace_urban

        return trace_urban(
            (inputs.tx.x, inputs.tx.y, inputs.tx.z), (inputs.rx.x, inputs.rx.y, inputs.rx.z),
            inputs.frequency_hz, inputs.tx_power_dbm, inputs.tx_pattern,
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


@app.post("/api/experiments/link", response_model=ExperimentPoint)
def experiment_link(inputs: RayTracingRequest) -> dict:
    with rt_session():
        from .ray_tracing import trace_urban

        return trace_urban(
            (inputs.tx.x, inputs.tx.y, inputs.tx.z), (inputs.rx.x, inputs.rx.y, inputs.rx.z),
            inputs.frequency_hz, inputs.tx_power_dbm, inputs.tx_pattern, include_coverage=False,
        )
