import os
import sys
import streamlit.web.cli as stcli # type: ignore

def resolve_path(path):
    if getattr(sys, 'frozen', False):
        resolved_path = os.path.abspath(os.path.join(sys._MEIPASS, path)) # type: ignore
    else:
        resolved_path = os.path.abspath(os.path.join(os.getcwd(), path))
    return resolved_path

if __name__ == "__main__":
    sys.argv = ["streamlit", "run", resolve_path("admin.py"), "--global.developmentMode=false"]
    sys.exit(stcli.main())