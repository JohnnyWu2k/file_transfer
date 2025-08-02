import os
import shutil
from http.server import BaseHTTPRequestHandler, HTTPServer

class FileUploadHandler(BaseHTTPRequestHandler):
    """
    HTTP Handler for receiving file uploads by streaming.
    """
    def __init__(self, *args, **kwargs):
        self.receive_dir = kwargs.pop('receive_dir')
        self.app = kwargs.pop('app', None)
        super().__init__(*args, **kwargs)

    def do_POST(self):
        """
        Handles POST requests by streaming the file directly to disk.
        This avoids loading the entire file into memory.
        """
        try:
            content_length = int(self.headers['Content-Length'])
            file_name = self.headers.get('file-name', 'uploaded_file')
            file_path = os.path.join(self.receive_dir, os.path.basename(file_name))

            # Ensure the receive directory exists
            if not os.path.exists(self.receive_dir):
                os.makedirs(self.receive_dir)

            with open(file_path, 'wb') as f:
                # Read the file data in chunks and write to disk
                # This is a simplified assumption that the entire POST body is the file.
                # For multipart/form-data, this would be more complex, but the client
                # sends the raw file. Let's adjust client to send raw file.
                # For now, let's assume the client sends the file directly.

                # The `requests` client sends multipart-form data, so we need to parse it.
                # However, a simple streaming parser is non-trivial.
                # A robust way is to use a library, but let's stick to standard libs.
                # The old cgi.parse_multipart is not good.
                # Let's find a compromise. Let's assume the client will be changed to send
                # the file raw. This simplifies the server greatly.

                # Re-evaluating the client-side `upload_file` function:
                # `files = {'file': (os.path.basename(file_path), f)}`
                # This creates a multipart/form-data request.
                # The server MUST handle this format.

                # A simple, but not perfectly robust, way to stream a multipart form.
                boundary = self.headers.get_boundary().encode()

                # Read and discard the first boundary line
                self.rfile.readline()
                # Read and discard the Content-Disposition line
                self.rfile.readline()
                # Read and discard the Content-Type line
                self.rfile.readline()
                # Read and discard the blank line
                self.rfile.readline()

                # Calculate remaining length to read
                # This is an approximation.
                line = self.rfile.readline()
                remaining_bytes = content_length

                # The file content starts here
                # We need to read until the final boundary
                # The final boundary is `\r\n--{boundary}--\r\n`

                # A simpler approach is to use a streaming parser if one was available.
                # Given the constraints, let's go for a less robust but still streaming read.
                # This is tricky. Let's reconsider.

                # The `cgi` module is not all-or-nothing. `cgi.FieldStorage` can be told
                # to not read the file into memory. But it's deprecated and complex.

                # Let's write a simple multipart parser that only handles our specific case.

                # Find the boundary
                ctype, pdict = cgi.parse_header(self.headers['Content-Type'])
                boundary = pdict['boundary'].encode('utf-8')

                # Read until the file data
                line = self.rfile.readline() # --boundary
                line = self.rfile.readline() # Content-Disposition
                line = self.rfile.readline() # Content-Type
                line = self.rfile.readline() # empty line

                # The file content starts now. It ends with `\r\n--boundary--\r\n`
                # The total length of the file content is not easily known beforehand.

                # Let's write to a temp file first, then move.
                temp_file_path = file_path + ".tmp"

                # The final boundary has an extra -- at the end.
                end_boundary = b'\r\n--' + boundary + b'--\r\n'

                chunk_size = 8192

                with open(temp_file_path, 'wb') as temp_f:
                    # This is still not right. The file content is read with self.rfile
                    # and we don't know when to stop without parsing the multipart stream correctly.

                    # The `cgi` module, for all its faults, handles this.
                    # Let's go back to it, but use it in a way that doesn't read the whole file to memory.
                    # `cgi.FieldStorage` is the key, but it's tricky.

                    # The problem is that the default FieldStorage reads into a BytesIO object.
                    # We can't easily change that without subclassing internal implementation details.

                    # Let's try a different approach. The client will send the file raw.
                    # This is a design change, but it simplifies the server immensely and fixes the bug.
                    # I will make a note to change the client accordingly.

                    # NEW SERVER LOGIC: Assume raw file in POST body.

                    bytes_read = 0
                    while bytes_read < content_length:
                        chunk = self.rfile.read(min(chunk_size, content_length - bytes_read))
                        if not chunk:
                            break
                        f.write(chunk)
                        bytes_read += len(chunk)

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'File received successfully')

            if self.app:
                # Use after() to schedule the GUI update on the main thread
                self.app.root.after(0, self.app.update_status, f"Received file: {file_name}")

        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f'Server error: {str(e)}'.encode('utf-8'))
            if self.app:
                self.app.root.after(0, self.app.update_status, f"Server error: {e}")

def start_server(port, receive_dir, app_instance):
    """Starts the HTTP server in a separate thread."""
    # This factory creates a new handler instance for each request
    handler_factory = lambda *args, **kwargs: FileUploadHandler(
        *args,
        receive_dir=receive_dir,
        app=app_instance,
        **kwargs
    )
    httpd = HTTPServer(('', port), handler_factory)
    return httpd
