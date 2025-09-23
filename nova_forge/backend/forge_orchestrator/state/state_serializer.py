"""
State serializer for Nova Forge workflow state management.

Provides efficient serialization and deserialization of workflow states
with support for multiple formats and compression schemes.
"""

from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum
import json
import pickle
import gzip
import base64
import logging
from datetime import datetime
import msgpack
import yaml

from .state_machine import WorkflowState

logger = logging.getLogger(__name__)


class SerializationFormat(Enum):
    """Supported serialization formats."""
    JSON = "json"
    PICKLE = "pickle"
    MSGPACK = "msgpack"
    YAML = "yaml"
    BINARY = "binary"


class CompressionMethod(Enum):
    """Supported compression methods."""
    NONE = "none"
    GZIP = "gzip"
    ZLIB = "zlib"


@dataclass
class SerializationResult:
    """Result of serialization operation."""
    data: bytes
    format: SerializationFormat
    compression: CompressionMethod
    original_size: int
    compressed_size: int
    compression_ratio: float
    serialization_time: float
    metadata: Dict[str, Any]


class StateSerializer:
    """
    Advanced state serializer with multiple format support.

    Provides efficient serialization and deserialization with automatic
    format detection, compression, and error handling.
    """

    def __init__(self,
                 default_format: SerializationFormat = SerializationFormat.JSON,
                 default_compression: CompressionMethod = CompressionMethod.GZIP):
        self.default_format = default_format
        self.default_compression = default_compression

        # Format handlers
        self.serializers = {
            SerializationFormat.JSON: self._serialize_json,
            SerializationFormat.PICKLE: self._serialize_pickle,
            SerializationFormat.MSGPACK: self._serialize_msgpack,
            SerializationFormat.YAML: self._serialize_yaml,
            SerializationFormat.BINARY: self._serialize_binary
        }

        self.deserializers = {
            SerializationFormat.JSON: self._deserialize_json,
            SerializationFormat.PICKLE: self._deserialize_pickle,
            SerializationFormat.MSGPACK: self._deserialize_msgpack,
            SerializationFormat.YAML: self._deserialize_yaml,
            SerializationFormat.BINARY: self._deserialize_binary
        }

        # Compression handlers
        self.compressors = {
            CompressionMethod.NONE: lambda data: data,
            CompressionMethod.GZIP: gzip.compress,
            CompressionMethod.ZLIB: self._zlib_compress
        }

        self.decompressors = {
            CompressionMethod.NONE: lambda data: data,
            CompressionMethod.GZIP: gzip.decompress,
            CompressionMethod.ZLIB: self._zlib_decompress
        }

    def serialize(self,
                  state: WorkflowState,
                  format: Optional[SerializationFormat] = None,
                  compression: Optional[CompressionMethod] = None,
                  include_metadata: bool = True) -> SerializationResult:
        """
        Serialize workflow state to bytes.

        Args:
            state: WorkflowState to serialize
            format: Serialization format (defaults to configured format)
            compression: Compression method (defaults to configured compression)
            include_metadata: Whether to include serialization metadata

        Returns:
            SerializationResult with serialized data and metadata
        """
        import time

        start_time = time.time()
        format = format or self.default_format
        compression = compression or self.default_compression

        try:
            # Serialize to intermediate format
            serializer = self.serializers.get(format)
            if not serializer:
                raise ValueError(f"Unsupported serialization format: {format}")

            intermediate_data = serializer(state)
            original_size = len(intermediate_data)

            # Apply compression
            compressor = self.compressors.get(compression)
            if not compressor:
                raise ValueError(f"Unsupported compression method: {compression}")

            compressed_data = compressor(intermediate_data)
            compressed_size = len(compressed_data)

            # Calculate metrics
            compression_ratio = compressed_size / original_size if original_size > 0 else 1.0
            serialization_time = time.time() - start_time

            # Create metadata
            metadata = {
                'workflow_id': state.workflow_id,
                'state_version': state.version,
                'serialized_at': datetime.now().isoformat(),
                'format': format.value,
                'compression': compression.value
            } if include_metadata else {}

            return SerializationResult(
                data=compressed_data,
                format=format,
                compression=compression,
                original_size=original_size,
                compressed_size=compressed_size,
                compression_ratio=compression_ratio,
                serialization_time=serialization_time,
                metadata=metadata
            )

        except Exception as e:
            logger.error(f"Serialization failed: {e}")
            raise

    def deserialize(self,
                    data: bytes,
                    format: Optional[SerializationFormat] = None,
                    compression: Optional[CompressionMethod] = None) -> WorkflowState:
        """
        Deserialize workflow state from bytes.

        Args:
            data: Serialized data bytes
            format: Serialization format (auto-detected if None)
            compression: Compression method (auto-detected if None)

        Returns:
            Deserialized WorkflowState
        """
        try:
            # Auto-detect format and compression if not provided
            if format is None or compression is None:
                detected_format, detected_compression = self._detect_format_and_compression(data)
                format = format or detected_format
                compression = compression or detected_compression

            # Decompress data
            decompressor = self.decompressors.get(compression)
            if not decompressor:
                raise ValueError(f"Unsupported compression method: {compression}")

            decompressed_data = decompressor(data)

            # Deserialize from intermediate format
            deserializer = self.deserializers.get(format)
            if not deserializer:
                raise ValueError(f"Unsupported serialization format: {format}")

            return deserializer(decompressed_data)

        except Exception as e:
            logger.error(f"Deserialization failed: {e}")
            raise

    def serialize_batch(self,
                       states: List[WorkflowState],
                       format: Optional[SerializationFormat] = None,
                       compression: Optional[CompressionMethod] = None) -> List[SerializationResult]:
        """Serialize multiple workflow states."""
        results = []
        for state in states:
            try:
                result = self.serialize(state, format, compression)
                results.append(result)
            except Exception as e:
                logger.warning(f"Failed to serialize state {state.workflow_id}: {e}")
                # Continue with other states

        return results

    def deserialize_batch(self,
                         data_list: List[bytes],
                         format: Optional[SerializationFormat] = None,
                         compression: Optional[CompressionMethod] = None) -> List[WorkflowState]:
        """Deserialize multiple workflow states."""
        states = []
        for data in data_list:
            try:
                state = self.deserialize(data, format, compression)
                states.append(state)
            except Exception as e:
                logger.warning(f"Failed to deserialize data: {e}")
                # Continue with other data

        return states

    def get_format_info(self, format: SerializationFormat) -> Dict[str, Any]:
        """Get information about a serialization format."""
        format_info = {
            SerializationFormat.JSON: {
                'human_readable': True,
                'cross_platform': True,
                'size_efficiency': 'medium',
                'speed': 'medium',
                'supports_binary': False
            },
            SerializationFormat.PICKLE: {
                'human_readable': False,
                'cross_platform': False,
                'size_efficiency': 'good',
                'speed': 'fast',
                'supports_binary': True
            },
            SerializationFormat.MSGPACK: {
                'human_readable': False,
                'cross_platform': True,
                'size_efficiency': 'excellent',
                'speed': 'fast',
                'supports_binary': True
            },
            SerializationFormat.YAML: {
                'human_readable': True,
                'cross_platform': True,
                'size_efficiency': 'poor',
                'speed': 'slow',
                'supports_binary': False
            },
            SerializationFormat.BINARY: {
                'human_readable': False,
                'cross_platform': True,
                'size_efficiency': 'excellent',
                'speed': 'very_fast',
                'supports_binary': True
            }
        }

        return format_info.get(format, {})

    def _serialize_json(self, state: WorkflowState) -> bytes:
        """Serialize state to JSON format."""
        state_dict = state.to_dict()
        json_str = json.dumps(state_dict, default=self._json_serializer, indent=None, separators=(',', ':'))
        return json_str.encode('utf-8')

    def _deserialize_json(self, data: bytes) -> WorkflowState:
        """Deserialize state from JSON format."""
        json_str = data.decode('utf-8')
        state_dict = json.loads(json_str)
        return WorkflowState.from_dict(state_dict)

    def _serialize_pickle(self, state: WorkflowState) -> bytes:
        """Serialize state to Pickle format."""
        return pickle.dumps(state)

    def _deserialize_pickle(self, data: bytes) -> WorkflowState:
        """Deserialize state from Pickle format."""
        return pickle.loads(data)

    def _serialize_msgpack(self, state: WorkflowState) -> bytes:
        """Serialize state to MessagePack format."""
        state_dict = state.to_dict()
        return msgpack.packb(state_dict, default=self._msgpack_serializer)

    def _deserialize_msgpack(self, data: bytes) -> WorkflowState:
        """Deserialize state from MessagePack format."""
        state_dict = msgpack.unpackb(data, raw=False)
        return WorkflowState.from_dict(state_dict)

    def _serialize_yaml(self, state: WorkflowState) -> bytes:
        """Serialize state to YAML format."""
        state_dict = state.to_dict()
        yaml_str = yaml.dump(state_dict, default_flow_style=False)
        return yaml_str.encode('utf-8')

    def _deserialize_yaml(self, data: bytes) -> WorkflowState:
        """Deserialize state from YAML format."""
        yaml_str = data.decode('utf-8')
        state_dict = yaml.safe_load(yaml_str)
        return WorkflowState.from_dict(state_dict)

    def _serialize_binary(self, state: WorkflowState) -> bytes:
        """Serialize state to custom binary format."""
        # This would implement a custom binary protocol
        # For now, use msgpack as the binary format
        return self._serialize_msgpack(state)

    def _deserialize_binary(self, data: bytes) -> WorkflowState:
        """Deserialize state from custom binary format."""
        # This would implement a custom binary protocol
        # For now, use msgpack as the binary format
        return self._deserialize_msgpack(data)

    def _json_serializer(self, obj: Any) -> Any:
        """Custom JSON serializer for non-standard types."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif hasattr(obj, 'value'):  # Enum types
            return obj.value
        elif hasattr(obj, '__dict__'):
            return obj.__dict__
        else:
            return str(obj)

    def _msgpack_serializer(self, obj: Any) -> Any:
        """Custom MessagePack serializer for non-standard types."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif hasattr(obj, 'value'):  # Enum types
            return obj.value
        else:
            return obj

    def _zlib_compress(self, data: bytes) -> bytes:
        """Compress data using zlib."""
        import zlib
        return zlib.compress(data)

    def _zlib_decompress(self, data: bytes) -> bytes:
        """Decompress data using zlib."""
        import zlib
        return zlib.decompress(data)

    def _detect_format_and_compression(self, data: bytes) -> Tuple[SerializationFormat, CompressionMethod]:
        """Auto-detect serialization format and compression method."""
        # Simple heuristic-based detection

        # Check for compression signatures
        compression = CompressionMethod.NONE
        actual_data = data

        # GZIP magic number
        if data.startswith(b'\x1f\x8b'):
            compression = CompressionMethod.GZIP
            try:
                actual_data = gzip.decompress(data)
            except:
                pass

        # zlib magic numbers
        elif data.startswith(b'\x78\x9c') or data.startswith(b'\x78\x01') or data.startswith(b'\x78\xda'):
            compression = CompressionMethod.ZLIB
            try:
                import zlib
                actual_data = zlib.decompress(data)
            except:
                pass

        # Detect format from decompressed data
        format = SerializationFormat.BINARY  # Default

        try:
            # Try JSON
            json.loads(actual_data.decode('utf-8'))
            format = SerializationFormat.JSON
        except:
            try:
                # Try YAML
                yaml.safe_load(actual_data.decode('utf-8'))
                format = SerializationFormat.YAML
            except:
                try:
                    # Try MessagePack
                    msgpack.unpackb(actual_data)
                    format = SerializationFormat.MSGPACK
                except:
                    try:
                        # Try Pickle
                        pickle.loads(actual_data)
                        format = SerializationFormat.PICKLE
                    except:
                        # Default to binary
                        format = SerializationFormat.BINARY

        return format, compression

    def benchmark_formats(self, state: WorkflowState, iterations: int = 100) -> Dict[str, Dict[str, float]]:
        """Benchmark different serialization formats."""
        import time

        results = {}

        for format in SerializationFormat:
            try:
                # Benchmark serialization
                start_time = time.time()
                for _ in range(iterations):
                    result = self.serialize(state, format, CompressionMethod.NONE)
                serialize_time = (time.time() - start_time) / iterations

                # Benchmark deserialization
                serialized_data = result.data
                start_time = time.time()
                for _ in range(iterations):
                    self.deserialize(serialized_data, format, CompressionMethod.NONE)
                deserialize_time = (time.time() - start_time) / iterations

                results[format.value] = {
                    'serialize_time': serialize_time * 1000,  # ms
                    'deserialize_time': deserialize_time * 1000,  # ms
                    'data_size': len(serialized_data),
                    'compression_ratio': 1.0  # No compression for benchmark
                }

            except Exception as e:
                logger.warning(f"Benchmark failed for format {format}: {e}")
                results[format.value] = {'error': str(e)}

        return results