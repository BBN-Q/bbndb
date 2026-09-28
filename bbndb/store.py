from __future__ import annotations
import json
import pickle
from typing import Any, Dict, Type, TypeVar, Generic, List, Optional
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

class Store:
    """
    A central registry for all Pydantic objects to replace the SQLAlchemy session.
    Handles referential integrity and serialization.
    """
    def __init__(self):
        # Registry: {ClassName: {id: object}}
        self._registry: Dict[str, Dict[int, Any]] = {}
        self._id_counter = 0

    def register(self, obj: BaseModel) -> int:
        """Registers an object and ensures it has a unique ID."""
        cls_name = obj.__class__.__name__
        if cls_name not in self._registry:
            self._registry[cls_name] = {}
        
        # If object doesn't have an id, assign one
        if not hasattr(obj, 'id') or obj.id is None:
            self._id_counter += 1
            obj.id = self._id_counter
            
        self._registry[cls_name][obj.id] = obj
        return obj.id

    def get(self, cls: Type[T], obj_id: int) -> Optional[T]:
        """Retrieve an object by its class and ID."""
        cls_name = cls.__name__
        return self._registry.get(cls_name, {}).get(obj_id)

    def get_id(self, cls: Type[T], label: str) -> Optional[int]:
        """Lookup an object ID by its label."""
        for obj in self.get_all(cls):
            if getattr(obj, 'label', None) == label:
                return obj.id
        return None

    def get_all(self, cls: Type[T]) -> List[T]:
        """Retrieve all objects of a certain class."""
        cls_name = cls.__name__
        return list(self._registry.get(cls_name, {}).values())

    def delete(self, obj: BaseModel):
        """Remove an object from the registry."""
        cls_name = obj.__class__.__name__
        if cls_name in self._registry and obj.id in self._registry[cls_name]:
            del self._registry[cls_name][obj.id]

    def save(self, path: str):
        """
        Saves the entire registry to a file.
        Since we are using Pydantic models and potentially circular references,
        we use pickle for the internal registry state to preserve the object graph.
        """
        with open(path, 'wb') as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: str) -> Store:
        """Loads the registry from a file."""
        with open(path, 'rb') as f:
            return pickle.load(f)

    def get_all_objects(self) -> List[Any]:
        """Retrieve every object registered in the store."""
        all_objs = []
        for class_map in self._registry.values():
            all_objs.extend(class_map.values())
        return all_objs

# Global store instance
store = Store()
