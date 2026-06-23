FROM python:3.11

WORKDIR /usr/src/app

COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt
RUN pip install cwltool

COPY utils.py utils.py
COPY plot_spectral_densities_cli.py plot_spectral_densities_cli.py
RUN chmod +x plot_spectral_densities_cli.py
COPY plot_traces_cli.py plot_traces_cli.py
RUN chmod +x plot_traces_cli.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
