# teikotechnical
This is Laren Edwards's repo containing files for the Teiko Technical interview.

Download this repo to a local directory, and then run the make file.
If it doesn't run all at once, you can run the individual segments:

make setup

make pipeline

make dashboard


If running on windows, may need to run:

make setup PYTHON=python

make pipeline PYTHON=python

make dashboard PYTHON=python


Your local server will start up an instance of the dashboard, connected to your local database.

Your terminal should provide the localhost where you can view the dashboard - typically http://localhost:8501/.
