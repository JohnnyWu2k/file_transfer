import os
import json
import threading
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import requests
from pyngrok import ngrok, conf

# Import from our new modules
from . import utils
from . import client
from . import server

class FileTransferApp:
    def __init__(self, root, root_dir):
        self.root = root
        self.root.title("Simple File Transfer ✈️")
        self.root.geometry("450x500")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Configuration
        self.root_dir = root_dir
        self.receive_directory = os.path.join(self.root_dir, 'receive')
        self.config_file = os.path.join(self.root_dir, 'config.json')
        if not os.path.exists(self.receive_directory):
            os.makedirs(self.receive_directory)

        # State variables
        self.selected_path = None
        self.httpd = None
        self.server_thread = None
        self.public_url = None
        self.user_authtoken = ""
        self.load_config()
        self.total_upload_size = 0 # For progress bar

        # UI Setup
        self._create_widgets()
        self.update_mode()

    def _create_widgets(self):
        # Mode selection
        mode_frame = tk.Frame(self.root)
        mode_frame.pack(pady=10)
        self.mode_var = tk.StringVar(value="server")
        tk.Radiobutton(mode_frame, text="Server (Receive)", variable=self.mode_var, value="server", command=self.update_mode).pack(side="left", padx=10)
        tk.Radiobutton(mode_frame, text="Client (Send)", variable=self.mode_var, value="client", command=self.update_mode).pack(side="left", padx=10)

        # --- Server Frame ---
        self.server_frame = tk.LabelFrame(self.root, text="Server Controls", padx=10, pady=10)
        tk.Label(self.server_frame, text="Local Port:").pack()
        self.port_entry = tk.Entry(self.server_frame); self.port_entry.insert(0, "8000"); self.port_entry.pack(pady=(0, 10))
        ngrok_frame = tk.Frame(self.server_frame)
        tk.Button(ngrok_frame, text="Configure API Key", command=self.configure_ngrok).pack(side="left", padx=5)
        tk.Button(ngrok_frame, text="Get API Key (Help)", command=lambda: webbrowser.open("https://dashboard.ngrok.com/get-started/your-authtoken")).pack(side="left", padx=5)
        ngrok_frame.pack(pady=5)
        self.server_button = tk.Button(self.server_frame, text="Start Server", command=self.toggle_server); self.server_button.pack(pady=10)
        self.share_frame = tk.Frame(self.server_frame)
        self.share_url_label = tk.Label(self.share_frame, text="", fg="blue", wraplength=350); self.share_url_label.pack(side="left", padx=(0, 5))
        self.copy_url_button = tk.Button(self.share_frame, text="Copy", command=self.copy_url, state=tk.DISABLED); self.copy_url_button.pack(side="left")

        # --- Client Frame ---
        self.client_frame = tk.LabelFrame(self.root, text="Client Controls", padx=10, pady=10)
        tk.Label(self.client_frame, text="Address or URL (from receiver):").pack(); self.url_entry = tk.Entry(self.client_frame, width=45); self.url_entry.pack(pady=5)
        tk.Label(self.client_frame, text="Port (only if using an IP address):").pack(); self.client_port_entry = tk.Entry(self.client_frame); self.client_port_entry.insert(0, "8000"); self.client_port_entry.pack(pady=5)
        select_buttons_frame = tk.Frame(self.client_frame)
        tk.Button(select_buttons_frame, text="Select File", command=self.select_file).pack(side="left", padx=5)
        tk.Button(select_buttons_frame, text="Select Folder", command=self.select_folder).pack(side="left", padx=5)
        select_buttons_frame.pack(pady=10)
        self.selected_path_label = tk.Label(self.client_frame, text="No file/folder selected.", wraplength=350); self.selected_path_label.pack(pady=5)
        self.upload_button = tk.Button(self.client_frame, text="Upload", command=self.upload, state=tk.DISABLED); self.upload_button.pack(pady=10)

        # --- Progress Bar ---
        self.progress_frame = tk.Frame(self.client_frame)
        self.progress_label = tk.Label(self.progress_frame, text=""); self.progress_label.pack()
        self.progress_bar = ttk.Progressbar(self.progress_frame, orient='horizontal', length=300, mode='determinate'); self.progress_bar.pack()

        # --- Status Bar ---
        self.status_bar = tk.Label(self.root, text="Welcome!", bd=1, relief=tk.SUNKEN, anchor=tk.W); self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f: self.user_authtoken = json.load(f).get('authtoken', '')
            except (json.JSONDecodeError, IOError): self.user_authtoken = ''

    def save_config(self):
        with open(self.config_file, 'w') as f: json.dump({'authtoken': self.user_authtoken}, f, indent=4)

    def update_status(self, message): self.status_bar.config(text=message)

    def update_mode(self):
        if self.mode_var.get() == "server":
            self.server_frame.pack(fill="x", padx=10, pady=5); self.client_frame.pack_forget(); self.share_frame.pack_forget()
            self.update_status("Server mode. Configure API Key for public sharing.")
        else:
            self.server_frame.pack_forget(); self.client_frame.pack(fill="x", padx=10, pady=5)
            self.update_status("Client mode. Enter address and select a file to send.")

    def copy_url(self):
        text = self.share_url_label.cget("text")
        if text: self.root.clipboard_clear(); self.root.clipboard_append(text); self.update_status("Address copied to clipboard!")

    def configure_ngrok(self):
        new_token = simpledialog.askstring("Configure ngrok API Key", "Please enter your ngrok API Key (authtoken):", initialvalue=self.user_authtoken, parent=self.root)
        if new_token is not None:
            new_token = new_token.strip()
            if new_token:
                try:
                    ngrok.set_auth_token(new_token); self.user_authtoken = new_token; self.save_config()
                    messagebox.showinfo("Success", "ngrok API Key saved and verified successfully!")
                except Exception as e: messagebox.showerror("Error", f"The provided ngrok API Key is invalid: {e}")
            else:
                self.user_authtoken = ""; self.save_config(); messagebox.showinfo("Info", "ngrok API Key removed.")

    def toggle_server(self):
        if self.httpd: self.stop_server()
        else: self.start_server()

    def start_server(self):
        if self.user_authtoken:
            try:
                conf.get_default().auth_token = self.user_authtoken
                listener = ngrok.connect(self.port_entry.get(), "http"); ngrok.disconnect(listener.public_url)
            except Exception:
                 messagebox.showerror("ngrok Error", "Failed to connect to ngrok. Your API Key may be invalid."); return

        try:
            port = int(self.port_entry.get())
            self.httpd = server.start_server(port, self.receive_directory, self)
            self.server_thread = threading.Thread(target=self.httpd.serve_forever, daemon=True); self.server_thread.start()
            self.server_button.config(text="Stop Server")
            if self.user_authtoken:
                self.update_status("Starting public tunnel via ngrok..."); threading.Thread(target=self.start_ngrok_tunnel, daemon=True).start()
            else:
                self.root.after(100, lambda: messagebox.showinfo("Local Network Mode", "No API Key. Server starting in LAN mode.", parent=self.root))
                self.on_address_ready(f"{utils.get_local_ip()}:{port}", True)
        except Exception as e: messagebox.showerror("Error", f"Could not start local server:\n{e}")

    def start_ngrok_tunnel(self):
        try:
            port = int(self.port_entry.get()); self.public_url = ngrok.connect(port, "http").public_url
            self.root.after(0, self.on_address_ready, self.public_url, False)
        except Exception as e:
            self.root.after(0, lambda e=e: messagebox.showerror("ngrok Error", f"Failed to start ngrok tunnel:\n\n{e}"))
            self.root.after(0, self.stop_server)

    def on_address_ready(self, address, is_lan):
        self.update_status("Server running in LAN mode." if is_lan else "Server running with Public URL.")
        self.share_url_label.config(text=address); self.copy_url_button.config(state=tk.NORMAL); self.share_frame.pack(pady=10)

    def stop_server(self):
        if self.public_url:
            try: ngrok.disconnect(self.public_url)
            except Exception: pass
            self.public_url = None
        if self.httpd:
            threading.Thread(target=self.httpd.shutdown, daemon=True).start(); self.httpd = None
        self.server_button.config(text="Start Server"); self.update_status("Server stopped.")
        self.share_frame.pack_forget(); self.copy_url_button.config(state=tk.DISABLED)

    def upload(self):
        if not self.selected_path: messagebox.showerror("Error", "Please select a file or folder."); return
        address = self.url_entry.get().strip(); port = self.client_port_entry.get().strip()
        if not address: messagebox.showerror("Error", "Address or URL cannot be empty."); return
        url = f"http://{address}:{port}" if not address.startswith("http") else address
        if ":" not in url.split("//")[1] and not port: messagebox.showerror("Error", "Port is required for IP address."); return

        self.upload_button.config(state=tk.DISABLED); self.update_status("Preparing to upload...")
        self.progress_frame.pack(pady=5); self.progress_bar['value'] = 0; self.progress_label.config(text="")

        threading.Thread(target=self.perform_upload, args=(url,), daemon=True).start()

    def perform_upload(self, url):
        temp_zip_path = None
        try:
            path_to_upload = self.selected_path
            if os.path.isdir(self.selected_path):
                self.root.after(0, self.update_status, "Compressing folder...")
                temp_zip_path = utils.compress_folder_to_temp(self.selected_path)
                path_to_upload = temp_zip_path

            self.total_upload_size = os.path.getsize(path_to_upload)
            self.root.after(0, self.update_status, f"Uploading {os.path.basename(path_to_upload)}...")
            self.root.after(0, self.reset_progress_bar)

            client.upload_file(path_to_upload, url, self.update_progress_threadsafe)

            self.root.after(0, messagebox.showinfo, "Success", "Upload successful!")
            self.root.after(0, self.update_status, "Upload complete.")
        except requests.exceptions.RequestException as e:
            self.root.after(0, messagebox.showerror, "Connection Error", f"Could not connect: {e}")
            self.root.after(0, self.update_status, "Connection failed.")
        except Exception as e:
            self.root.after(0, messagebox.showerror, "Error", f"An error occurred: {e}")
            self.root.after(0, self.update_status, "An error occurred.")
        finally:
            if temp_zip_path: os.remove(temp_zip_path)
            self.root.after(0, lambda: self.upload_button.config(state=tk.NORMAL))
            self.root.after(1000, self.progress_frame.pack_forget)

    def reset_progress_bar(self):
        self.progress_bar['value'] = 0
        self.progress_bar['maximum'] = self.total_upload_size
        self.progress_label.config(text=f"0 / {self.total_upload_size//1024} KB (0%)")

    def update_progress_threadsafe(self, bytes_sent, total_size):
        self.root.after(0, self.update_progress, bytes_sent, total_size)

    def update_progress(self, bytes_sent, total_size):
        if total_size > 0:
            self.progress_bar['value'] = bytes_sent
            self.progress_bar['maximum'] = total_size
            percent = (bytes_sent / total_size) * 100
            self.progress_label.config(text=f"{bytes_sent//1024} / {total_size//1024} KB ({percent:.0f}%)")

    def on_closing(self):
        if self.httpd: self.stop_server()
        self.root.destroy()

    def select_file(self):
        path = filedialog.askopenfilename(); self.handle_path_selection(path)

    def select_folder(self):
        path = filedialog.askdirectory(); self.handle_path_selection(path)

    def handle_path_selection(self, path):
        if path:
            self.selected_path = path
            self.selected_path_label.config(text=os.path.basename(path))
            self.upload_button.config(state=tk.NORMAL)
