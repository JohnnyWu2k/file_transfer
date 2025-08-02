import os
import socket
import shutil
import tempfile

def get_local_ip():
    """Gets the local IP address of the machine."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0)
        s.connect(('10.254.254.254', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

def compress_folder_to_temp(folder_path):
    """
    Compresses a folder to a temporary ZIP file.
    Returns the path to the temporary ZIP file.
    """
    temp_dir = tempfile.gettempdir()
    base_name = os.path.join(temp_dir, os.path.basename(folder_path))
    zip_path = shutil.make_archive(base_name, 'zip', folder_path)
    return zip_path
