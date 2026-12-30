# teikotechnical
This is Laren Edwards's repo containing files for the Teiko Technical interview.


Download this repo to a local directory, and then run the make file.

Your local server will start up an instance of the dashboard in your browser, connected to your local database.

Your terminal should provide the localhost where you can view the dashboard - typically http://localhost:8501/.



If the make file doesn't run all at once, you can run the individual segments:

make setup

make pipeline

make dashboard


This should work fine in Codespaces. If running on windows though, may need to run:

make setup PYTHON=python

make pipeline PYTHON=python

make dashboard PYTHON=python


