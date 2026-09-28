# BBNDB

BBNDB is the configuration database for the BBN Qubit Measurement Framework. It provides a shared, typed system for storing instrument, qubit, and filter configurations used by Auspex and QGL.

## Architecture

The library has been modernized to move away from a relational database (SQLAlchemy/SQLite) in favor of a typed object graph powered by Pydantic. 

Instead of managing SQL tables and migrations, BBNDB now uses a central Store that manages the lifecycle and relationships of configuration objects. This approach ensures that all configurations are validated at runtime and can be easily serialized to disk as a single state file.

## Key Features

* Runtime Validation: Pydantic ensures that all configuration parameters (frequencies, power levels, etc.) meet specified constraints the moment they are created.
* Relational Integrity: The system preserves complex relationships between objects (e.g., Qubits linked to DC Sources and Measurement channels) without requiring a database connection.
* Simple Persistence: The entire state of the configuration library can be saved to and loaded from a binary file, eliminating the need for database migrations.

## Installation

Install the package using pip:

```bash
pip install .
```

For development, use editable mode:

```bash
pip install -e .
```

## Basic Usage

### Creating Configurations

Objects are automatically registered in the global store upon instantiation.

```python
from bbndb.qgl import Qubit, DCSource
from bbndb.store import store

# Create a DC source
dc = DCSource(label="Bias1", model="Keysight", level=0.1)

# Create a Qubit and link it to the DC source
q = Qubit(label="Q1", frequency=5.1e9, bias_source=dc)
```

### Saving and Loading State

You can save the entire configuration graph to a file and reload it later.

```python
from bbndb.store import store

# Save the current state to disk
store.save("experiment_config.pkl")

# Load the state into a new store instance
new_store = store.load("experiment_config.pkl")
q = new_store.get(Qubit, 1)
```

## Development

The project uses `pyproject.toml` for build configuration and `pytest` for validation. To run the tests:

```bash
export PYTHONPATH=$PYTHONPATH:.
pytest tests/
```
