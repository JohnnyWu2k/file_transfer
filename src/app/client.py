import requests
import os

def upload_file_stream(file_path, url, progress_callback=None):
    """
    Uploads a file to the given URL using a streaming approach.
    This reads the file in chunks, avoiding high memory usage.

    Args:
        file_path (str): The path to the file to upload.
        url (str): The destination URL.
        progress_callback (function): A callback to report progress.
                                      It receives (bytes_sent, total_bytes).
    """
    file_size = os.path.getsize(file_path)

    # This is a generator that reads the file in chunks
    def file_generator():
        bytes_sent = 0
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(4096) # 4KB chunks
                if not chunk:
                    if progress_callback: # Final update to ensure it reaches 100%
                        progress_callback(bytes_sent, file_size)
                    break
                bytes_sent += len(chunk)
                if progress_callback:
                    # The callback is called from a background thread,
                    # so the GUI must use root.after() to update itself.
                    progress_callback(bytes_sent, file_size)
                yield chunk

    headers = {
        'Content-Type': 'application/octet-stream',
        'file-name': os.path.basename(file_path)
    }

    # Use the generator for the data parameter to stream the upload
    response = requests.post(url, data=file_generator(), headers=headers, timeout=300)
    response.raise_for_status() # Raise an exception for bad status codes
    return response

# This is the public function the GUI will call
def upload_file(file_path, url, progress_callback=None):
    return upload_file_stream(file_path, url, progress_callback)
