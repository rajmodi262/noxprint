import multiprocessing
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from noxprint.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
