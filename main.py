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

# Potlačení known pywebview/WebView2 chyb na Windows:
# - rekurzivní serializace .NET objektů (AccessibilityObject, Font.Style.Bold...)
# - přístup k WebView2 COM objektům mimo UI thread při inicializaci
# Všechny jsou benigní — aplikace funguje správně.
logging.getLogger("pywebview").setLevel(logging.CRITICAL)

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
