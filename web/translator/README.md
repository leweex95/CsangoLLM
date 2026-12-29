# Translator (F01)

Requires Node 22 or later. No dependencies or tracking. Input is held in page memory.

From the repository root:

```sh
node web/translator/build.mjs artifacts/translator-build
node --test web/translator/client.test.js web/translator/ui.test.js
python -m http.server 8080 --directory artifacts/translator-build
```

For browser verification with installed Chrome, run
`node web/translator/browser-check.mjs` after building. Set `CHROME_PATH`
if Chrome is installed elsewhere. Screenshots are saved to
`artifacts/f01-screenshots/`. Run `python -m pytest web/translator/test_contract.py`
from the repository root to validate the client fixtures against A02.

Open http://localhost:8080/?provider=mock for the explicitly labeled development
mock. The mock echoes input and does not translate. Without that parameter the
client calls POST /translate on the same origin. Set `?api=http://localhost:8000`
to use another base URL; that server must permit the frontend origin via CORS.
Only configure a trusted API. The client sends text only on submit, with a
15 second timeout and a local limit of 5000 UTF-16 code units.

F07 can connect the production service using the v1 translate request, response
and error contracts in `contracts/`. No automatic mock fallback is enabled.
