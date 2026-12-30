.PHONY: setup pipeline dashboard

PYTHON ?= python3

setup:
	$(PYTHON) -m pip install -r requirements.txt

pipeline:
	$(PYTHON) pipeline.py

dashboard: pipeline
	$(PYTHON) -m streamlit run streamlit_app.py --server.address=0.0.0.0 --server.headless=true
