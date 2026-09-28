import pytest
import networkx as nx
from bbndb.store import Store, store as global_store
from pydantic import BaseModel
from bbndb.qgl import Qubit, DCSource, Measurement, Edge
from bbndb.auspex import StreamSelect, Demodulate, Integrate, Average, Write

class MockModel(BaseModel):
    id: int | None = None
    name: str

class PipelineManager:
    """A simple implementation of PipelineManager for testing purposes."""
    def __init__(self):
        self.meas_graph = nx.DiGraph()
    
    def show_pipeline(self, subgraph=None):
        return "Pipeline graph representation"

def test_store_registration():
    store = Store()
    obj = MockModel(name="test")
    # In our actual models, __init__ calls store.register
    # For this generic test, we call it manually
    store.register(obj)
    
    assert obj.id is not None
    assert store.get(MockModel, obj.id) == obj
    assert len(store.get_all(MockModel)) == 1

def test_store_serialization():
    store = Store()
    obj1 = MockModel(name="obj1")
    obj2 = MockModel(name="obj2")
    store.register(obj1)
    store.register(obj2)
    
    path = "test_store.pkl"
    store.save(path)
    
    loaded_store = Store.load(path)
    assert len(loaded_store.get_all(MockModel)) == 2
    assert loaded_store.get(MockModel, obj1.id).name == "obj1"
    assert loaded_store.get(MockModel, obj2.id).name == "obj2"

def test_referential_identity():
    # This is the most important test: does pickle preserve the graph?
    from bbndb.qgl import Qubit, DCSource
    
    # Clear global store to ensure a clean test
    global_store._registry = {}
    global_store._id_counter = 0
    
    dc = DCSource(label="DC1", model="ModelX", level=1.0)
    # Qubit __init__ registers itself in global_store
    q = Qubit(label="Q1", frequency=5e9, bias_source=dc)
    
    path = "test_graph.pkl"
    global_store.save(path)
    
    loaded_store = Store.load(path)
    loaded_q = loaded_store.get(Qubit, q.id)
    loaded_dc = loaded_store.get(DCSource, dc.id)
    
    assert loaded_q is not None
    assert loaded_dc is not None
    assert loaded_q.bias_source is loaded_dc
    assert loaded_q.bias_source.level == 1.0

def test_realistic_experiment_graph():
    """
    Test a complex, realistic experiment configuration to ensure the Store
    preserves all relational identities and graph structures.
    """
    # 1. Setup: Clear global store for a clean test
    global_store._registry = {}
    global_store._id_counter = 0
    
    # 2. Create Hardware
    # Two qubits sharing one DC source (testing shared identity)
    shared_dc = DCSource(label="SharedBias", model="Keysight", level=0.1)
    q1 = Qubit(label="Q1", frequency=5.0e9, bias_source=shared_dc)
    q2 = Qubit(label="Q2", frequency=5.1e9, bias_source=shared_dc)
    
    # Unique DC source for Q3
    dc3 = DCSource(label="Bias3", model="Keysight", level=0.2)
    q3 = Qubit(label="Q3", frequency=5.2e9, bias_source=dc3)
    
    # 3. Create Measurements and Connectivity
    m1 = Measurement(label="Meas1", control_chan=q1)
    q1.measure_chan = m1
    
    edge12 = Edge(label="E1-2", source=q1, target=q2)
    edge23 = Edge(label="E2-3", source=q2, target=q3)
    
    # 4. Create an Auspex Pipeline for Q1
    pm = PipelineManager()
    ss1 = StreamSelect(label="SS1", qubit_name="Q1")
    ss1.pipelineMgr = pm
    
    # Chain: StreamSelect -> Demodulate -> Integrate -> Average -> Write
    pipeline_end = (ss1.add(Demodulate(label="Demod1"))
                    .add(Integrate(label="Int1"))
                    .add(Average(label="Avg1"))
                    .add(Write(label="Out1", filename="q1_data.auspex")))
    
    # 5. Persistence: Save the entire state
    path = "realistic_test.pkl"
    global_store.save(path)
    
    # 6. Load: Load into a completely new Store instance
    loaded_store = Store.load(path)
    
    # 7. Verifications
    
    # Verify Qubits and shared DC source identity
    l_q1 = loaded_store.get(Qubit, q1.id)
    l_q2 = loaded_store.get(Qubit, q2.id)
    l_q3 = loaded_store.get(Qubit, q3.id)
    l_shared_dc = loaded_store.get(DCSource, shared_dc.id)
    l_dc3 = loaded_store.get(DCSource, dc3.id)
    
    assert l_q1 is not None and l_q2 is not None and l_q3 is not None
    assert l_q1.bias_source is l_shared_dc
    assert l_q2.bias_source is l_shared_dc
    assert l_q1.bias_source is l_q2.bias_source  # Shared identity preserved
    assert l_q3.bias_source is l_dc3
    
    # Verify Connectivity
    l_edge12 = loaded_store.get(Edge, edge12.id)
    assert l_edge12.source is l_q1
    assert l_edge12.target is l_q2
    
    # Verify Pipeline Chain
    l_write = loaded_store.get(Write, pipeline_end.id)
    assert l_write.filename == "q1_data.auspex"
    assert l_write.label == "Out1"
    
    # Verify the total count of objects to ensure nothing was lost
    all_objs = loaded_store.get_all_objects()
    assert len(all_objs) >= 13
