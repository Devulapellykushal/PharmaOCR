"""File hashing utilities."""
import hashlib
from typing import BinaryIO


def calculate_file_hash(file: BinaryIO, algorithm: str = "sha256") -> str:
    """
    Calculate hash of a file.
    
    Args:
        file: File-like object
        algorithm: Hash algorithm (sha256, md5, etc.)
        
    Returns:
        Hexadecimal hash string
    """
    hash_obj = hashlib.new(algorithm)
    
    # Reset file pointer
    file.seek(0)
    
    # Read file in chunks
    chunk_size = 8192
    while chunk := file.read(chunk_size):
        hash_obj.update(chunk)
    
    # Reset file pointer again
    file.seek(0)
    
    return hash_obj.hexdigest()


def calculate_file_size(file: BinaryIO) -> int:
    """
    Calculate file size.
    
    Args:
        file: File-like object
        
    Returns:
        File size in bytes
    """
    current_pos = file.tell()
    file.seek(0, 2)  # Seek to end
    size = file.tell()
    file.seek(current_pos)  # Restore position
    return size

