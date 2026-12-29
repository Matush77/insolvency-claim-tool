"""python3 main.py [inbox] [output]: opens the window."""
import sys
from pathlib import Path

if __name__ == "__main__":
    import gui

    here = Path(__file__).resolve().parent
    folders = [Path(value) for value in sys.argv[1:3]]
    gui.run(*(folders + [here / "demo/inbox", here / "out"][len(folders):]))
