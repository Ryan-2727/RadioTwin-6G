"""Wire shapes for ISAC results, independent of the simulation configuration."""

from typing import Literal

from typing_extensions import NotRequired, TypedDict

from .isac import CfarMode, Modulation, ReceiverMode, Window

Number = int | float
Point = tuple[Number, Number, Number]


class Target(TypedDict):
    range_m: Number
    velocity_m_s: Number
    echo_db: Number


class OfdmConfiguration(TypedDict):
    range_m: Number
    velocity_m_s: Number
    subcarriers: int
    symbols: int
    snr_db: Number | None
    window: NotRequired[Window]
    interpolate: NotRequired[bool]
    cfar_mode: NotRequired[CfarMode]
    modulation: NotRequired[Modulation]
    receiver_mode: NotRequired[ReceiverMode]
    cfar_enabled: NotRequired[bool]


class JointConfiguration(TypedDict):
    targets: list[Target]
    echo_snr_db: Number
    eb_n0_db: Number | None
    pfa: float
    subcarriers: int
    symbols: int
    seed: int
    window: NotRequired[Window]
    interpolate: NotRequired[bool]
    cfar_mode: NotRequired[CfarMode]
    modulation: NotRequired[Modulation]
    receiver_mode: NotRequired[ReceiverMode]


class RoadConfiguration(TypedDict):
    sample_index: int
    echo_snr_db: Number
    pfa: float
    seed: int
    include_mti: NotRequired[bool]
    clutter_source: NotRequired[Literal["analytic", "rt"]]


class Metadata(TypedDict):
    python: str
    numpy: str
    seed: int
    elapsed_ms: float


class JointMetadata(TypedDict):
    python: str
    numpy: str
    seed: int
    frame_bits_sha256: str
    elapsed_ms: float


class RoadMetadata(TypedDict):
    python: str
    numpy: str
    geometry_sha256: str
    elapsed_ms: float


class Waveform(TypedDict):
    carrier_hz: float
    subcarrier_spacing_hz: float
    occupied_bandwidth_hz: float
    cyclic_prefix_s: float
    symbol_period_s: float
    observation_s: float


class GridPoint(TypedDict):
    range_index: int
    velocity_index: int
    range_m: float
    velocity_m_s: float


class InterpolatedPoint(TypedDict):
    range_m: float
    velocity_m_s: float


class Peak(GridPoint):
    range_error_m: float
    velocity_error_m_s: float
    interpolated: NotRequired[InterpolatedPoint]


class Detection(GridPoint):
    relative_power_db: float
    above_threshold_db: float | None
    interpolated: NotRequired[InterpolatedPoint]


class Cfar(TypedDict):
    training_cells: int
    guard_half_width_bins: int
    threshold_crossings: int
    mode: NotRequired[CfarMode]
    nominal_pfa: NotRequired[float]


class Spectrum(TypedDict):
    range_m: list[float]
    velocity_m_s: list[float]
    relative_power_db: list[list[float]]


class DetectedSpectrum(Spectrum):
    cfar: Cfar
    detections: list[Detection]


class OfdmResult(TypedDict):
    mode: Literal["analytic"]
    model: str
    configuration: OfdmConfiguration
    metadata: Metadata
    waveform: Waveform
    range_bin_m: float
    velocity_bin_m_s: float
    range_m: list[float]
    velocity_m_s: list[float]
    relative_power_db: list[list[float]]
    peak: Peak
    cfar: NotRequired[Cfar]
    detections: NotRequired[list[Detection]]


class PilotChannel(TypedDict):
    estimator: Literal["ls_full_band_unit_pilot"]
    eb_n0_reference: Literal["mean_received_subcarrier_energy"]
    timing_reference_ns: float
    mean_subcarrier_power_gain: float
    ls_mse: float


class Communication(TypedDict):
    eb_n0_db: Number | None
    bit_count: int
    bit_errors: int
    ber: float
    theoretical_ber: float | None
    cp_samples: int
    channel: NotRequired[PilotChannel]


class CirPath(TypedDict):
    kind: Literal["Direct", "Reflection", "Diffraction"]
    vertices_m: list[Point]
    delay_ns: float
    gain_db: float | None
    cir_real: float
    cir_imag: float


class Cir(TypedDict):
    engine: str
    variant: str
    seed: int
    path_samples: int
    paths: list[CirPath]


class RtChannel(Cir):
    frequency_hz: float
    tx_m: Point
    rx_m: Point
    tx_pattern: Literal["iso", "dipole"]
    tx_power_dbm: float
    max_depth: int
    diffraction: bool
    coherent_power_dbm: float | None
    rms_delay_spread_ns: float | None


class RtClutter(Cir):
    frequency_hz: float
    amplitude_scale: float


class JointResult(TypedDict):
    mode: Literal["analytic", "ray_traced"]
    model: str
    configuration: JointConfiguration
    metadata: JointMetadata
    waveform: Waveform
    range_m: list[float]
    velocity_m_s: list[float]
    relative_power_db: list[list[float]]
    cfar: Cfar
    detections: list[Detection]
    communication: Communication
    rt_channel: NotRequired[RtChannel]


class Position(TypedDict):
    x: Number
    y: Number
    z: Number


class Route(TypedDict):
    id: str
    start_m: Position
    end_m: Position
    default_tx_m: Position
    sample_spacing_m: int
    speed_m_s: int


class RoadEcho(TypedDict):
    position_m: Point
    range_m: float
    radial_velocity_m_s: float
    round_trip_delay_s: float
    doppler_hz: float
    direct_visible: bool
    intersected_building: int | None
    reflectivity_db: Number
    echo_power_db_re_reference: float | None


class RoadComparison(DetectedSpectrum):
    vehicle_truth_bin_hit: bool
    zero_doppler_power_fraction: float


class RoadComparisons(TypedDict):
    clean: RoadComparison
    clutter: RoadComparison
    suppressed: RoadComparison
    mti: NotRequired[RoadComparison]


class RoadResult(TypedDict):
    mode: Literal["analytic", "ray_traced"]
    model: str
    configuration: RoadConfiguration
    metadata: RoadMetadata
    route: Route
    radar_position_m: Point
    time_s: float
    vehicle_velocity_m_s: Point
    vehicle: RoadEcho
    static_scatterers: list[RoadEcho]
    reference_range_m: float
    waveform: Waveform
    comparisons: RoadComparisons
    rt_clutter: NotRequired[RtClutter]


class RoadTrajectorySample(TypedDict):
    time_s: float
    vehicle: RoadEcho
    zero_doppler_blind: bool


class RoadTrajectoryResult(TypedDict):
    mode: Literal["analytic"]
    radar_position_m: Point
    samples: list[RoadTrajectorySample]
    static_scatterers: list[RoadEcho]
