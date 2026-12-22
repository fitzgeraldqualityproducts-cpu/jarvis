"""`python -m builder` opens the cartoon page. Jarvis has to be running: his worker makes the videos."""
import urllib.request
import webbrowser

URL = "http://localhost:8765/cartoons"

if __name__ == "__main__":
    try:
        urllib.request.urlopen(URL, timeout=5).close()
        webbrowser.open(URL)
        print("The cartoon page is open in your browser.")
    except OSError:
        print("Jarvis isn't running. Start him first, then open this again.")
