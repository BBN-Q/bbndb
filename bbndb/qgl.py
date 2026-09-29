from __future__ import annotations
import numpy as np
import os
from typing import List, Optional, Dict, Any, Union, Type, TypeVar
from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from .store import store, StoreModel

# Type variable for generic lookups
T = TypeVar("T", bound="BaseItem")

class BaseItem(StoreModel):
    id: Optional[int] = None
    label: str
    
    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)

    def __repr__(self):
        return f"{self.__class__.__name__}('{self.label}')"

    def __str__(self):
        return self.__repr__()

class ChannelDatabase(StoreModel):
    id: Optional[int] = None
    label: str
    time: Optional[datetime] = None
    notes: Optional[str] = None
    
    channels: List[Channel] = Field(default_factory=list)
    generators: List[Generator] = Field(default_factory=list)
    transmitters: List[Transmitter] = Field(default_factory=list)
    receivers: List[Receiver] = Field(default_factory=list)
    transceivers: List[Transceiver] = Field(default_factory=list)
    instruments: List[Instrument] = Field(default_factory=list)
    processors: List[Processor] = Field(default_factory=list)
    attenuators: List[Attenuator] = Field(default_factory=list)
    dc_sources: List[DCSource] = Field(default_factory=list)
    spectrum_analyzers: List[SpectrumAnalyzer] = Field(default_factory=list)

    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)

    def all_instruments(self):
        return (self.generators + self.transmitters + self.receivers + 
                self.transceivers + self.instruments + self.processors + 
                self.attenuators + self.dc_sources + self.spectrum_analyzers)

class Instrument(BaseItem):
    model: str
    address: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)

class Attenuator(Instrument):
    channels: List[AttenuatorChannel] = Field(default_factory=list)

    def get_chan(self, name: Union[int, str]) -> AttenuatorChannel:
        if isinstance(name, int):
            name = f"-{name}"
        matches = [c for c in self.channels if c.label.endswith(name)]
        if not matches:
            raise ValueError(f"Could not find a channel name on attenuator {self.label} ending with {name}")
        if len(matches) > 1:
            raise ValueError(f"Found {len(matches)} matches for channels on attenuator {self.label} whose names end with {name}")
        return matches[0]

    def ch(self, name: Union[int, str]) -> AttenuatorChannel:
        return self.get_chan(name)

    def __getitem__(self, value: Union[int, str]) -> AttenuatorChannel:
        return self.get_chan(value)

class Generator(Instrument):
    power: float
    frequency: float
    reference: Optional[str] = None
    output: bool = True
    spectrumanalyzer_id: Optional[int] = None
    dc_source_id: Optional[int] = None
    phys_chans: List[PhysicalChannel] = Field(default_factory=list)

class SpectrumAnalyzer(Instrument):
    lo_source: Optional[Generator] = None
    phys_chans: List[PhysicalChannel] = Field(default_factory=list)

class DCSource(Instrument):
    output: bool = False
    level: float = 0.0
    mode: str = 'current'
    pump_source: Optional[Generator] = None
    phys_chans: List[PhysicalChannel] = Field(default_factory=list)
    qubit_id: Optional[int] = None

class Receiver(Instrument):
    stream_types: str = "raw"
    trigger_source: str = "external"
    record_length: int = 1024
    sampling_rate: float = 1e9
    vertical_scale: float = 1.0
    number_segments: int = 1
    number_waveforms: int = 1
    number_averages: int = 100
    transceiver_id: Optional[int] = None
    acquire_mode: str = "digitizer"
    reference: str = "external"
    reference_freq: float = 10e6
    stream_sel: str
    channels: List[PhysicalChannel] = Field(default_factory=list)

    @field_validator('acquire_mode')
    @classmethod
    def validate_acquire_mode(cls, v):
        if v not in ['digitizer', 'averager']:
            raise ValueError('acquire_mode must be digitizer or averager')
        return v

    @field_validator('reference')
    @classmethod
    def validate_reference(cls, v):
        if v not in ['external', 'internal']:
            raise ValueError('reference must be external or internal')
        return v

    @field_validator('trigger_source')
    @classmethod
    def validate_trigger_source(cls, v):
        if v not in ['external', 'internal']:
            raise ValueError('trigger_source must be external or internal')
        return v

    def get_chan(self, name: Union[int, str]) -> PhysicalChannel:
        if isinstance(name, int):
            name = f"-{name}"
        matches = [c for c in self.channels if c.label.endswith(name)]
        if not matches:
            raise ValueError(f"Could not find a channel name on receiver {self.label} ending with {name}")
        if len(matches) > 1:
            raise ValueError(f"Found {len(matches)} matches for channels on receiver {self.label} whose names end with {name}")
        return matches[0]

    def ch(self, name: Union[int, str]) -> PhysicalChannel:
        return self.get_chan(name)

    def __getitem__(self, value: Union[int, str]) -> PhysicalChannel:
        return self.get_chan(value)

class Transmitter(Instrument):
    trigger_interval: float = 100e-6
    trigger_source: str = "external"
    master: bool = False
    sequence_file: Optional[str] = None
    transceiver_id: Optional[int] = None
    serial_port: Optional[str] = None
    dac: Optional[int] = None
    params: Dict[str, Any] = Field(default_factory=dict)
    channels: List[PhysicalChannel] = Field(default_factory=list)

    @field_validator('trigger_source')
    @classmethod
    def validate_trigger_source(cls, v):
        if v not in ['external', 'internal', 'system']:
            raise ValueError('trigger_source must be external, internal, or system')
        return v

    def get_chan(self, name: Union[int, str]) -> PhysicalChannel:
        if isinstance(name, int):
            name = f"-{name}"
        matches = [c for c in self.channels if c.label.endswith(name)]
        if not matches:
            raise ValueError(f"Could not find a channel name on transmitter {self.label} ending with {name}")
        if len(matches) > 1:
            raise ValueError(f"Found {len(matches)} matches for channels on transmitter {self.label} whose names end with {name}")
        return matches[0]

    def ch(self, name: Union[int, str]) -> PhysicalChannel:
        return self.get_chan(name)

    def __getitem__(self, value: Union[int, str]) -> PhysicalChannel:
        return self.get_chan(value)

class Processor(Instrument):
    transceiver_id: Optional[int] = None
    master: bool = False
    trigger_interval: float = 100e-6
    trigger_source: str = "internal"
    channels: List[DigitalInput] = Field(default_factory=list)

    def get_chan(self, name: Union[int, str]) -> DigitalInput:
        if isinstance(name, int):
            name = f"-{name}"
        matches = [c for c in self.channels if c.label.endswith(name)]
        if not matches:
            raise ValueError(f"Could not find an input channel name on processor {self.label} ending with {name}")
        if len(matches) > 1:
            raise ValueError(f"Found {len(matches)} matches for input channels on processor {self.label} whose names end with {name}")
        return matches[0]

    def ch(self, name: Union[int, str]) -> DigitalInput:
        return self.get_chan(name)

    def __getitem__(self, value: Union[int, str]) -> DigitalInput:
        return self.get_chan(value)

class Transceiver(BaseItem):
    model: str
    master: Optional[str] = None
    address: str
    initialize_separately: bool = True
    receivers: List[Receiver] = Field(default_factory=list)
    transmitters: List[Transmitter] = Field(default_factory=list)
    processors: List[Processor] = Field(default_factory=list)

    @property
    def number_samples(self):
        if not self.receivers:
            return 0
        lengths = set([r.record_length for r in self.receivers])
        if len(lengths) > 1:
            print("Warning: different number of samples specified on different instruments. Returning first instrument's value.")
        return self.receivers[0].record_length

    @number_samples.setter
    def number_samples(self, value):
        for r in self.receivers:
            r.record_length = value

    @property
    def trigger_interval(self):
        if not self.transmitters:
            return 0.0
        intervals = set([t.trigger_interval for t in self.transmitters])
        if len(intervals) > 1:
            print("Warning: different trigger intervals specified on different instruments. Returning first instrument's value.")
        return self.transmitters[0].trigger_interval

    @trigger_interval.setter
    def trigger_interval(self, value):
        for t in self.transmitters:
            t.trigger_interval = value

    def tx(self, name: Union[int, str]):
        if len(self.transmitters) == 1 and isinstance(name, int):
            return self.transmitters[0].get_chan(f"-Tx{name:02d}-1")
        return self.get_thing("transmitters", name)

    def rx(self, name: Union[int, str]):
        if len(self.receivers) == 1 and isinstance(name, int):
            return self.receivers[0].get_chan(f"-{name:02d}")
        return self.get_thing("receivers", name)

    def mark(self, name: Union[int, str]):
        if len(self.transmitters) == 1 and isinstance(name, int):
            return self.transmitters[0].get_chan(f"-Tx{name:02d}-M")
        return self.get_thing("transmitters", name)

    def px(self, name: Union[int, str]):
        return self.get_thing("processors", name)

    def get_thing(self, thing_type: str, name: Union[int, str]):
        if isinstance(name, int):
            name = f"_U{name}"
        items = getattr(self, thing_type)
        matches = [c for c in items if c.label.endswith(name)]
        if not matches:
            raise ValueError(f"Could not find a {thing_type} name on transceiver {self.label} ending with {name}")
        if len(matches) > 1:
            raise ValueError(f"Found {len(matches)} matches for {thing_type} on transceiver {self.label} whose names end with {name}")
        return matches[0]

class Channel(BaseItem):
    type: str = "channel"
    label: str
    channel_db_id: Optional[int] = None

class PhysicalChannel(Channel):
    instrument: Optional[str] = None
    translator: Optional[str] = None
    sampling_rate: float = 1.2e9
    delay: float = 0.0
    generator_id: Optional[int] = None
    generator: Optional[Generator] = None
    spectrumanalyzer_id: Optional[int] = None
    spectrumanalyzer: Optional[SpectrumAnalyzer] = None
    dc_source_id: Optional[int] = None
    dc_source: Optional[DCSource] = None
    log_chans: List[LogicalChannel] = Field(default_factory=list)
    transmitter_id: Optional[int] = None
    transmitter: Optional[Transmitter] = None
    receiver_id: Optional[int] = None
    receiver: Optional[Receiver] = None

    def q(self):
        for lc in self.log_chans:
            if isinstance(lc, Qubit):
                return lc
        return None

class LogicalChannel(Channel):
    frequency: float = 0.0
    pulse_params: Dict[str, Any] = Field(default_factory=dict)
    phys_chan_id: Optional[int] = None
    phys_chan: Optional[PhysicalChannel] = None
    gate_chan_id: Optional[int] = None
    gate_chan: Optional[LogicalChannel] = None
    parametric_chan_id: Optional[int] = None
    parametric_chan: Optional[LogicalChannel] = None

class PhysicalMarkerChannel(PhysicalChannel):
    gate_buffer: float = 0.0
    gate_min_width: float = 0.0
    sequence_file: Optional[str] = None
    channel: int

class DigitalInput(PhysicalChannel):
    channel: int
    processor_id: Optional[int] = None
    processor: Optional[Processor] = None
    meas_chan_id: Optional[int] = None
    meas_chan: Optional[Measurement] = None

class PhysicalQuadratureChannel(PhysicalChannel):
    amp_factor: float = 1.0
    phase_skew: float = 0.0
    i_channel_offset: float = 0.0
    q_channel_offset: float = 0.0
    i_channel_amp_factor: float = 1.0
    q_channel_amp_factor: float = 1.0
    attenuation: float = 0.0
    channel: int
    sequence_file: Optional[str] = None
    extra_meta: Dict[str, Any] = Field(default_factory=dict)

class AttenuatorChannel(PhysicalChannel):
    channel: int
    attenuation: float = 0.0
    attenuator_id: Optional[int] = None
    attenuator: Optional[Attenuator] = None

class ReceiverChannel(PhysicalChannel):
    channel: int
    attenuation: float = 0.0
    receiver_chan_id: Optional[int] = None

class LogicalMarkerChannel(LogicalChannel):
    meas_chan_id: Optional[int] = None
    
    def __init__(self, **data):
        if "pulse_params" not in data:
            data["pulse_params"] = {'shape_fun': "constant", 'length': 10e-9}
        super().__init__(**data)

class Qubit(LogicalChannel):
    bias_source_id: Optional[int] = None
    bias_source: Optional[DCSource] = None
    measure_chan: Optional[Measurement] = None
    bias_pairs: Dict[float, Dict[str, float]] = Field(default_factory=dict)
    
    # Add this to ensure Pydantic knows the type for hydration
    model_config = {"arbitrary_types_allowed": True}

    
    def __init__(self, **data):
        if "pulse_params" not in data:
            data["pulse_params"] = {
                'length': 20e-9,
                'piAmp': 1.0,
                'pi2Amp': 0.5,
                'shape_fun': "gaussian",
                'cutoff': 2,
                'drag_scaling': 0,
                'sigma': 5e-9
            }
        super().__init__(**data)

    def add_bias_pairs(self, biases=None, freqs_q=None, freqs_r=None):
        if not (biases or freqs_q or freqs_r):
            if not self.bias_source:
                raise ValueError("bias_source not set")
            biases = [self.bias_source.level]
            freqs_q = self.frequency + (self.phys_chan.generator.frequency if self.phys_chan and self.phys_chan.generator else 0)
            freqs_r = (self.measure_chan.autodyne_freq if self.measure_chan else 0) + \
                      (self.measure_chan.phys_chan.generator.frequency if self.measure_chan and self.measure_chan.phys_chan and self.measure_chan.phys_chan.generator else 0)
        
        if not isinstance(biases, list): biases = [biases]
        if not isinstance(freqs_q, list): freqs_q = [freqs_q]
        if not isinstance(freqs_r, list): freqs_r = [freqs_r]
        
        if not all(len(l) == len(biases) for l in [freqs_q, freqs_r]):
             raise ValueError("Biases and frequencies must have the same length")
             
        for b, fq, fr in zip(biases, freqs_q, freqs_r):
            self.bias_pairs[b] = {'freq_q': fq, 'freq_r': fr}

class Measurement(LogicalChannel):
    meas_type: str = 'autodyne'
    autodyne_freq: float = 0.0
    control_chan_id: Optional[int] = None
    control_chan: Optional[Qubit] = None
    trig_chan: Optional[LogicalMarkerChannel] = None
    receiver_chan_id: Optional[int] = None
    receiver_chan: Optional[ReceiverChannel] = None
    processor_chan: Optional[DigitalInput] = None

    @field_validator('meas_type')
    @classmethod
    def validate_meas_type(cls, v):
        if v not in ['autodyne', 'homodyne']:
            raise ValueError('meas_type must be autodyne or homodyne')
        return v

    def __init__(self, **data):
        if "pulse_params" not in data:
            data["pulse_params"] = {
                'length': 100.0e-9,
                'amp': 1.0,
                'shape_fun': "tanh",
                'cutoff': 2,
                'sigma': 1e-9
            }
        super().__init__(**data)

class Edge(LogicalChannel):
    source_id: Optional[int] = None
    source: Optional[Qubit] = None
    target_id: Optional[int] = None
    target: Optional[Qubit] = None
    cnot_impl: Optional[str] = None

    def __init__(self, **data):
        if "pulse_params" not in data:
            data["pulse_params"] = {
                'length': 20e-9,
                'amp': 1.0,
                'phase': 0.0,
                'shape_fun': "gaussian",
                'cutoff': 2,
                'drag_scaling': 0,
                'sigma': 5e-9,
                'riseFall': 20e-9
            }
        super().__init__(**data)

    def isforward(self, source, target):
        nodes = (self.source, self.target)
        if (source not in nodes) or (target not in nodes):
            raise ValueError('One of {0} is not a node in the edge'.format((source, target)))
        return (self.source, self.target) == (source, target)
