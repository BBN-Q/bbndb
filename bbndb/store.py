from __future__ import annotations
import json
import pickle
from typing import Any, Dict, Type, TypeVar, Generic, List, Optional, Union
from pydantic import BaseModel

T = TypeVar("T", bound="StoreModel")

# Global registry to map class names to class objects for JSON loading
CLASS_REGISTRY: Dict[str, Type[StoreModel]] = {}

class StoreModel(BaseModel):
    """
    Base class for all models stored in the Store.
    Automatically registers subclasses for JSON serialization.
    """
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        CLASS_REGISTRY[cls.__name__] = cls

class Store:
    """
    A central registry for all Pydantic objects to replace the SQLAlchemy session.
    Handles referential integrity and serialization.
    """
    def __init__(self):
        # Registry: {ClassName: {id: object}}
        self._registry: Dict[str, Dict[int, Any]] = {}
        self._id_counter = 0

    def register(self, obj: StoreModel) -> int:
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

    def delete(self, obj: StoreModel):
        """Remove an object from the registry."""
        cls_name = obj.__class__.__name__
        if cls_name in self._registry and obj.id in self._registry[cls_name]:
            del self._registry[cls_name][obj.id]

    def save(self, path: str):
        """Saves the entire registry to a file using pickle."""
        with open(path, 'wb') as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: str) -> Store:
        """Loads the registry from a file using pickle."""
        with open(path, 'rb') as f:
            return pickle.load(f)

    def save_json(self, path: str):
        """
        Saves the registry to a JSON file.
        Flattens object references to IDs to avoid infinite recursion and preserve identity.
        """
        output = {
            "id_counter": self._id_counter,
            "registry": {}
        }
        for cls_name, objects in self._registry.items():
            output["registry"][cls_name] = {}
            for obj_id, obj in objects.items():
                # Manually construct the data dict to avoid Pydantic's recursive model_dump
                data = {}
                for field_name in obj.__class__.model_fields:
                    val = getattr(obj, field_name)
                    if isinstance(val, StoreModel):
                        data[field_name] = val.id
                    elif isinstance(val, list):
                        # Handle lists of StoreModels
                        data[field_name] = [item.id if isinstance(item, StoreModel) else item for item in val]
                    else:
                        # For other types, we can use a simple conversion or just the value
                        # If it's a complex type (like datetime), we might need to convert it to string
                        if hasattr(val, "isoformat"):
                            data[field_name] = val.isoformat()
                        else:
                            data[field_name] = val
                output["registry"][cls_name][obj_id] = data
        
        with open(path, 'w') as f:
            json.dump(output, f, indent=2)

    @classmethod
    def load_json(cls, path: str) -> Store:
        """
        Loads the registry from a JSON file and hydrates object references.
        """
        with open(path, 'r') as f:
            data = json.load(f)
        
        new_store = cls()
        new_store._id_counter = data["id_counter"]
        
        # Pass 1: Instantiate all objects
        for cls_name, objects in data["registry"].items():
            model_cls = CLASS_REGISTRY.get(cls_name)
            if not model_cls:
                continue
            
            for obj_id, obj_data in objects.items():
                # To prevent Pydantic from validating IDs as objects during instantiation,
                # we temporarily replace ID references with None or a dummy.
                # However, a cleaner way is to use model_construct() which skips validation.
                obj = model_cls.model_construct(**obj_data)
                obj.id = int(obj_id)
                new_store._registry.setdefault(cls_name, {})[obj.id] = obj
        
        # Pass 2: Hydrate references
        for cls_name, objects in new_store._registry.items():
            for obj in objects.values():
                new_store._hydrate_object(obj)
                
        return new_store

    def _hydrate_object(self, obj: StoreModel):
        """Replaces ID references with actual object references."""
        # Access model_fields from the class, not the instance, to avoid Pydantic deprecation
        for field_name, field_info in obj.__class__.model_fields.items():
            val = getattr(obj, field_name)
            if isinstance(val, int):
                # Determine if this field is intended to be a StoreModel
                model_type = self._extract_model_type(field_info.annotation)
                if model_type:
                    ref_obj = self.get(model_type, val)
                    if ref_obj:
                        setattr(obj, field_name, ref_obj)
            elif isinstance(val, list):
                # Handle lists of StoreModels
                model_type = self._extract_model_type(
                    # Handle List[T]
                    getattr(field_info.annotation, "__args__", [None])[0] 
                    if getattr(field_info.annotation, "__origin__", None) is list 
                    else field_info.annotation
                )
                if model_type:
                    hydrated_list = []
                    for item in val:
                        if isinstance(item, int):
                            ref_obj = self.get(model_type, item)
                            hydrated_list.append(ref_obj if ref_obj else item)
                        else:
                            hydrated_list.append(item)
                    setattr(obj, field_name, hydrated_list)


    def _extract_model_type(self, annotation: Any) -> Optional[Type[StoreModel]]:
        """Helper to extract StoreModel type from type hints (including Optional/Union)."""
        # Handle Optional[T] / Union[T, None]
        if getattr(annotation, "__origin__", None) is Union:
            for arg in annotation.__args__:
                if isinstance(arg, type) and issubclass(arg, StoreModel):
                    return arg
        if isinstance(annotation, type) and issubclass(annotation, StoreModel):
            return annotation
        return None

    def get_all_objects(self) -> List[Any]:
        """Retrieve every object registered in the store."""
        all_objs = []
        for class_map in self._registry.values():
            all_objs.extend(class_map.values())
        return all_objs

# Global store instance
store = Store()
