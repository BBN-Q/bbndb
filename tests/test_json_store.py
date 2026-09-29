import pytest
import os
from bbndb.store import Store, store as global_store
from bbndb.qgl import Qubit, DCSource, Edge
from bbndb.auspex import StreamSelect, Demodulate, Write

def test_json_serialization_roundtrip():
    """
    Verify that a complex graph can be saved to JSON and loaded back
    while preserving referential identity.
    """
    # 1. Setup: Clear global store
    global_store._registry = {}
    global_store._id_counter = 0
    
    # 2. Create a graph with shared references and circularity
    dc = DCSource(label="DC1", model="Keysight", level=1.0)
    q1 = Qubit(label="Q1", frequency=5.0e9, bias_source=dc)
    q2 = Qubit(label="Q2", frequency=5.1e9, bias_source=dc) # Shared DC
    
    edge = Edge(label="E1-2", source=q1, target=q2)
    
    # Auspex pipeline
    ss = StreamSelect(label="SS1", qubit_name="Q1")
    demod = Demodulate(label="Demod1")
    # We don't need to call .add() which requires a PipelineManager, 
    # we just need to ensure the Store sees a reference for the test.
    # In a real scenario, the PipelineManager's graph handles this, 
    # but for Store testing, we just need the object to be in the registry.
    global_store.register(demod)

    
    # 3. Save to JSON
    json_path = "test_roundtrip.json"
    try:
        global_store.save_json(json_path)
        
        # 4. Load into a new store
        loaded_store = Store.load_json(json_path)
        
        # 5. Verifications
        l_q1 = loaded_store.get(Qubit, q1.id)
        l_q2 = loaded_store.get(Qubit, q2.id)
        l_dc = loaded_store.get(DCSource, dc.id)
        l_edge = loaded_store.get(Edge, edge.id)
        
        assert l_q1 is not None
        assert l_q2 is not None
        assert l_dc is not None
        
        # Check shared identity
        assert l_q1.bias_source is l_dc
        assert l_q2.bias_source is l_dc
        assert l_q1.bias_source is l_q2.bias_source
        
        # Check relational links
        assert l_edge.source is l_q1
        assert l_edge.target is l_q2
        
    finally:
        if os.path.exists(json_path):
            print("aslkdjaslkjd")
            # os.remove(json_path)

def test_json_empty_store():
    """Test saving and loading an empty store."""
    json_path = "test_empty.json"
    try:
        empty_store = Store()
        empty_store.save_json(json_path)
        loaded_store = Store.load_json(json_path)
        assert len(loaded_store.get_all_objects()) == 0
    finally:
        if os.path.exists(json_path):
            print("aslkdjaslkjd")
            # os.remove(json_path)
