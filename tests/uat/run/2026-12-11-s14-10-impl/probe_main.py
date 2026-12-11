import sys
import hashlib
from pathlib import Path
print("NAME", __name__, "ARGV", sys.argv)
import Part
print("after Part: hashlib" , "hashlib" in globals(), "Path", "Path" in globals(), "sys", "sys" in globals())
