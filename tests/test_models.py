import pytest
from bbndb.qgl import Qubit, DCSource, Measurement, LogicalMarkerChannel, Edge
from bbndb.auspex import StreamSelect, Demodulate, Integrate, Average, Write
from bbndb.store import store
import copy

def test_qubit_relational_graph():
    """Test that Qubit, DCSource, and Measurement link correctly."""
    dc = DCSource(label="Bias1", model="Keysight", level=0.1)
    q = Qubit(label="Q1", frequency=5.1e9, bias_source=dc)
    
    # Create a measurement for the qubit
    m = Measurement(label="Meas1", control_chan=q)
    q.measure_chan = m
    
    assert q.bias_source == dc
    assert q.measure_chan == m
    assert m.control_chan == q

def test_edge_connectivity():
    """Test that Edges correctly link two Qubits."""
    q1 = Qubit(label="Q1", frequency=5.0e9)
    q2 = Qubit(label="Q2", frequency=5.1e9)
    edge = Edge(label="E1-2", source=q1, target=q2)
    
    assert edge.source == q1
    assert edge.target == q2
    assert edge.isforward(q1, q2) is True
    assert edge.isforward(q2, q1) is False

def test_pipeline_chaining():
    """Test the .add() chaining logic from auspex."""
    ss = StreamSelect(label="SS1", qubit_name="Q1")
    
    # Mock a pipeline manager since we don't have the full PipelineManager class yet
    class MockPipelineMgr:
        def __init__(self):
            import networkx as nx
            self.meas_graph = nx.DiGraph()
        def show_pipeline(self, subgraph=None):
            return "Graph shown"

    ss.pipelineMgr = MockPipelineMgr()
    
    # Chain: StreamSelect -> Demodulate -> Integrate -> Average -> Write
    pipeline = (ss.add(Demodulate(label="Demod"))
                 .add(Integrate(label="Int"))
                 .add(Average(label="Avg"))
                 .add(Write(label="Out")))
    
    assert isinstance(pipeline, Write)
    assert pipeline.label == "Out"

def test_pydantic_validation():
    """Test that invalid data is rejected."""
    from pydantic import ValidationError
    
    with pytest.raises(ValidationError):
        # Demodulate frequency must be between -10GHz and 10GHz
        Demodulate(label="Bad", frequency=20e9)
        
    with pytest.raises(ValidationError):
        # Display plot_dims must be 0, 1, or 2
        from bbndb.auspex import Display
        Display(label="Bad", plot_dims=5)

def test_deep_copy_preservation():
    """Test that copy.deepcopy preserves the relational graph."""
    dc = DCSource(label="DC1", model="ModelX", level=1.0)
    q = Qubit(label="Q1", frequency=5e9, bias_source=dc)
    
    q_copy = copy.deepcopy(q)
    dc_copy = copy.deepcopy(dc)
    
    # The copy of the qubit should have its own copy of the DC source
    assert q_copy.bias_source is not q.bias_source
    assert q_copy.bias_source.label == "DC1"
    # But the internal reference should be consistent
    assert q_copy.bias_source is not dc_copy # because we deepcopied them separately
