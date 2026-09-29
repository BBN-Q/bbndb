from __future__ import annotations
import numpy as np
import os
from typing import List, Optional, Dict, Any, Union, Type, TypeVar
from pydantic import BaseModel, Field, field_validator
from .store import store, StoreModel

# Type variable for generic lookups
T = TypeVar("T", bound="BaseNode")

class BaseNode(StoreModel):
    id: Optional[int] = None
    label: Optional[str] = None
    qubit_name: Optional[str] = None
    node_type: Optional[str] = None
    hash_val: int = Field(default_factory=lambda: int(np.random.randint(np.iinfo(np.uint32).max, dtype=np.uint32)))
    
    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)

    def __repr__(self):
        return f"{self.__class__.__name__} {self.label} ({self.qubit_name})"

    def __str__(self):
        return self.__repr__()

class Connection(BaseModel):
    id: Optional[int] = None
    node1_id: Optional[int] = None
    node2_id: Optional[int] = None
    node1_name: str = "source"
    node2_name: str = "dest"
    pipeline_name: str
    time: Optional[Any] = None

    def __init__(self, **data):
        super().__init__(**data)
        store.register(self)

class FilterProxy(BaseNode):
    # In a real scenario, pipelineMgr would be a reference to a PipelineManager object
    # For now, we keep it as an Any or Optional field
    pipelineMgr: Any = None 

    def add(self, filter_obj: BaseNode, connector_out="source", connector_in="dest"):
        if not self.pipelineMgr:
            raise Exception("This filter does not know about any pipeline manager.")

        filter_obj.pipelineMgr = self.pipelineMgr
        filter_obj.qubit_name = self.qubit_name
        # Note: meas_graph logic would be handled by the pipelineMgr
        self.pipelineMgr.meas_graph.add_node(filter_obj.hash_val, node_obj=filter_obj)
        self.pipelineMgr.meas_graph.add_edge(self.hash_val, filter_obj.hash_val, connector_in=connector_in, connector_out=connector_out)
        return filter_obj

    def drop(self):
        if not self.pipelineMgr:
            return
        import networkx as nx
        desc = list(nx.algorithms.dag.descendants(self.pipelineMgr.meas_graph, self.hash_val))
        desc.append(self.hash_val)
        for n_hash in desc:
            n = self.pipelineMgr.meas_graph.nodes[n_hash]['node_obj']
            store.delete(n)
        self.pipelineMgr.meas_graph.remove_nodes_from(desc)

class Demodulate(FilterProxy):
    frequency: float = 10e6
    bandwidth: float = 5e6
    follow_axis: Optional[str] = None
    follow_freq_offset: Optional[float] = None
    decimation_factor: int = 4

    @field_validator('frequency')
    @classmethod
    def validate_frequency(cls, v):
        if not (-10.0e9 <= v <= 10.0e9):
            raise ValueError('frequency must be between -10GHz and 10GHz')
        return v

    @field_validator('bandwidth')
    @classmethod
    def validate_bandwidth(cls, v):
        if not (0.0 <= v <= 100.0e6):
            raise ValueError('bandwidth must be between 0 and 100MHz')
        return v

    @field_validator('decimation_factor')
    @classmethod
    def validate_decimation_factor(cls, v):
        if v not in range(1, 101):
            raise ValueError('decimation_factor must be in range 1-100')
        return v

class Average(FilterProxy):
    axis: str = "averages"
    threshold: float = 0.5

class Framer(FilterProxy):
    axis: str

class FidelityKernel(FilterProxy):
    save_kernel: bool = False
    optimal_integration_time: bool = False
    set_threshold: bool = True
    zero_mean: bool = False
    logistic_regression: bool = False
    tolerance: float = 1.0e-3

class Integrate(FilterProxy):
    simple_kernel: bool = True
    kernel: Optional[str] = None
    bias: float = 0.0
    box_car_start: float = 0.0
    box_car_stop: float = 100.0e-9
    demod_frequency: float = 0.0

    @field_validator('box_car_start')
    @classmethod
    def validate_start(cls, v):
        if not (0.0 <= v <= 1e-4):
            raise ValueError('box_car_start must be between 0 and 100ns')
        return v

    @field_validator('box_car_stop')
    @classmethod
    def validate_stop(cls, v):
        if not (0.0 <= v <= 1e-4):
            raise ValueError('box_car_stop must be between 0 and 100ns')
        return v

class Correlate(FilterProxy):
    pass

class OutputProxy(FilterProxy):
    pass

class Display(OutputProxy):
    plot_dims: int = 0
    plot_mode: str = "quad"

    @field_validator('plot_dims')
    @classmethod
    def validate_dims(cls, v):
        if v not in [0, 1, 2]:
            raise ValueError('plot_dims must be 0, 1, or 2')
        return v

class Write(OutputProxy):
    filename: str = "output.auspex"
    groupname: str = "main"
    datasetname: str = "data"
    add_date: bool = False

class Buffer(OutputProxy):
    max_size: Optional[int] = None

class StreamSelect(BaseNode):
    dsp_channel: int = 1
    stream_type: str = 'raw'
    if_freq: float = 0.0
    kernel_data: Optional[bytes] = None
    kernel_bias: float = 0.0
    threshold: float = 0.0
    threshold_invert: bool = False
    
    pipelineMgr: Any = None

    @field_validator('stream_type')
    @classmethod
    def validate_stream_type(cls, v):
        if v not in ["raw", "demodulated", "integrated", "averaged"]:
            raise ValueError('Invalid stream_type')
        return v

    def add(self, filter_obj: BaseNode, connector_out="source", connector_in="dest"):
        if not self.pipelineMgr:
            raise Exception("This qubit does not know about any pipeline manager.")

        filter_obj.qubit_name = self.qubit_name
        filter_obj.pipelineMgr = self.pipelineMgr
        if self.hash_val not in self.pipelineMgr.meas_graph.nodes():
            self.pipelineMgr.meas_graph.add_node(self.hash_val, node_obj=self)
        self.pipelineMgr.meas_graph.add_node(filter_obj.hash_val, node_obj=filter_obj)
        self.pipelineMgr.meas_graph.add_edge(self.hash_val, filter_obj.hash_val, connector_in=connector_in, connector_out=connector_out)
        return filter_obj

    def clear_pipeline(self):
        import networkx as nx
        if not self.pipelineMgr: return
        desc = nx.algorithms.dag.descendants(self.pipelineMgr.meas_graph, self.hash_val)
        for n_hash in desc:
            n = self.pipelineMgr.meas_graph.nodes[n_hash]['node_obj']
            store.delete(n)

    def create_default_pipeline(self, average=True, buffers=False):
        Output = Buffer if buffers else Write
        if average:
            if self.stream_type.lower() == "raw":
                self.add(Demodulate(label=f"Demodulate {self.qubit_name}")).add(Integrate()).add(Average()).add(Output(groupname=self.qubit_name+'-raw_int'))
            if self.stream_type.lower() == "demodulated":
                self.add(Integrate()).add(Average()).add(Output(groupname=self.qubit_name+'-demod_int'))
            if self.stream_type.lower() == "integrated":
                self.add(Average()).add(Output(groupname=self.qubit_name+'-main'))
            if self.stream_type.lower() == "averaged":
                self.add(Output(groupname=self.qubit_name+'-avg'))
        else:
            if self.stream_type.lower() == "raw":
                self.add(Demodulate()).add(Integrate()).add(Output(groupname=self.qubit_name+'-raw_int'))
            if self.stream_type.lower() == "demodulated":
                self.add(Integrate()).add(Output(groupname=self.qubit_name+'-demod_int'))
            if self.stream_type.lower() == "integrated":
                self.add(Output(groupname=self.qubit_name+'-main'))
            if self.stream_type.lower() == "averaged":
                raise Exception("Cannot have averaged stream without averaging?!")

    def show_pipeline(self):
        import networkx as nx
        if not self.pipelineMgr: return
        desc = list(nx.algorithms.dag.descendants(self.pipelineMgr.meas_graph, self.hash_val)) + [self.hash_val]
        subgraph = self.pipelineMgr.meas_graph.subgraph(desc)
        return self.pipelineMgr.show_pipeline(subgraph=subgraph)

    def node_label(self):
        return self.__repr__()
