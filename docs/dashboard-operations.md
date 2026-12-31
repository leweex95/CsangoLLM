# Dashboard operations

The public dashboard provides aggregate research views. Private operations run
against the console on the host PC. GitHub Pages never stores corpus entries or
console credentials.

1. Start the existing CsangoLLM console and MLflow services on the host PC.
2. Open `http://127.0.0.1:18770/lab/console/operations.html?view=data` and copy
   the pairing token. The token changes when the console restarts.
3. Open the public dashboard on that PC and connect with the token. Allow
   local network access if the browser asks. The token is retained for the
   current browser tab and can be removed with Disconnect.
4. Use Annotation to edit the training queue and save revisions. Create a
   private dataset version from the same view. The release preserves the frozen
   validation and test partitions. New translation strings currently require a
   verified sealed fingerprint index, so the release endpoint rejects them
   until that check is available.
5. Use Training to choose the local or authorized private Kaggle backend.
   Registry opens the local MLflow UI when healthy. Other visitors can browse
   published aggregate evidence without a connection.

The browser must support loopback access from HTTPS. Remote visitors cannot
reach the host PC through their own loopback address. No public model serving
or remote access tunnel is configured.
