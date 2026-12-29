from pathlib import Path
from fastapi.responses import HTMLResponse

@app.get("/vault", response_class=HTMLResponse)
def vault():

    template = (
        Path(__file__).parent
        / "templates"
        / "vault.html"
    )
    
    return HTMLResponse(template.read_text())
