# Windows workspace setup

The public dashboard and local workspace share the same interface. For private
operations, open the local workspace at `http://127.0.0.1:18770/`. It connects
to its own console without copying a token. The public website remains available
for visitors and can still be paired manually when needed.

The [Windows installer script](../deploy/Install-CsangoLLM.ps1) installs
per-user prerequisites using Windows Package Manager when needed, downloads
two pinned public Git revisions, installs the pinned MLflow version in a
virtual environment, and registers the existing local startup components.
It opens the workspace and creates a desktop shortcut after a successful start.
Existing private data and startup shortcuts are preserved.

Download and inspect the script before running it with PowerShell. Windows
execution policy and publisher warnings still apply. The script does not
disable security controls or automatically elevate. A signed installer and
independently verified release checksum would provide stronger distribution
assurance. Avoid running a mutable remote script directly from the web.

Fresh installations have no private dataset configured. Published aggregates
remain available at the public dashboard. Private annotation, releases and
training require an existing authorized private dataset and console configuration.
The installer does not download corpus data, model weights or credentials.
GitHub Pages cannot install or start software on a visitor's PC.

To use the public URL with the local bridge, the browser may ask for loopback
network permission. The local workspace avoids the cross-origin pairing step.
Its services bind to loopback. Keep the public site's manual pairing protection
in place.
