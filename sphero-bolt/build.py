"""Builds the whole site into dist/ (used by Render)."""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
dist = root / "dist"

subprocess.run([sys.executable, "-m", "pygbag", "--build", "--ume_block=0", "game"], cwd=root, check=True)
shutil.rmtree(dist, ignore_errors=True)
shutil.copytree(root / "web", dist)
shutil.copytree(root / "game" / "build" / "web", dist / "game")
page = dist / "game" / "index.html"
html = page.read_text(encoding="utf-8")
extra = (root / "mobile.html").read_text(encoding="utf-8")
html = html.replace("</body>", extra + "</body>") if "</body>" in html else html + extra
page.write_text(html, encoding="utf-8")
print("Site built in", dist)
