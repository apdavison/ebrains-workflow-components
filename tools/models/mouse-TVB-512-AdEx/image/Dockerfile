FROM python:3.8-slim

WORKDIR /home/tool

# TVB + scientific stack. tvb-library pulls scipy/numba; neo+nixio give the
# standardised Neo/NIX output. (TODO: pin tvb-library/tvb-data for reproducibility.)
RUN pip install --no-cache-dir numpy h5py scipy numba \
    && pip install --no-cache-dir --upgrade tvb-library tvb-data \
    && pip install --no-cache-dir "neo==0.13.0" "nixio==1.5.3"

# Model + connectivity, vendored from the SC3 mouse TVB-AdEx model
# (L. Kusch & N. Tort-Colet). See README.md.
COPY Zerlaut.py Zerlaut.py
COPY nuu_tools_simulation.py nuu_tools_simulation.py
COPY nuu_parameter_Mouse_512.py nuu_parameter_Mouse_512.py
COPY Connectivity_nuria_v1.h5 Connectivity_nuria_v1.h5

COPY simulate_mouse512_cli.py simulate_mouse512_cli.py
RUN chmod +x simulate_mouse512_cli.py

ENV PATH="/home/tool:$PATH"

CMD [ "/bin/bash" ]
