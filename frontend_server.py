import http.server
import socketserver
import os
import sys

def run_server(port=8080):
    # Determine base directory
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        
    frontend_dir = os.path.join(base_dir, 'frontend')
    
    # If the frontend directory exists next to the exe, use it. Otherwise serve current dir.
    if os.path.exists(frontend_dir):
        os.chdir(frontend_dir)
    else:
        os.chdir(base_dir)

    Handler = http.server.SimpleHTTPRequestHandler
    # Allow port reuse
    socketserver.TCPServer.allow_reuse_address = True
    
    with socketserver.TCPServer(("", port), Handler) as httpd:
        print(f"Serving frontend files on port {port}...")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    run_server()
