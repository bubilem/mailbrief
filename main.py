import sys
import logging
import os
import webview
from gui.api import Api

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Potlačení known pywebview/WebView2 warningů při ukončení na Windows
# (WinError 5 při mazání dočasné cache složky — benigní, aplikace se zavře správně)
logging.getLogger("pywebview").setLevel(logging.ERROR)

logger = logging.getLogger(__name__)


def main():
    api = Api()
    html_path = os.path.join(os.path.dirname(__file__), "gui", "app.html")

    window = webview.create_window(
        title="Mailbrief",
        url=f"file:///{html_path.replace(os.sep, '/')}",
        js_api=api,
        width=1100,
        height=720,
        min_size=(800, 500),
        background_color="#0f1117",
    )

    logger.info("Spouštím Mailbrief")
    webview.start(debug=False)


if __name__ == "__main__":
    main()
