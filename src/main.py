import os
import sys
import tkinter as tk

# Add the 'src' directory to the Python path to allow for absolute imports from 'app'
# This ensures that 'from app.gui import ...' works correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.gui import FileTransferApp

def main():
    """
    Main function to set up and run the application.
    """
    # The root directory of the project is the parent of the 'src' directory
    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    root = tk.Tk()
    # Pass the root directory to the app so it can manage paths consistently
    app = FileTransferApp(root, ROOT_DIR)
    root.mainloop()

if __name__ == "__main__":
    main()
