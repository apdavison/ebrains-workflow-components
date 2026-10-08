FROM condaforge/miniforge3:26.7.2-0

# Create the NEST conda environment from an explicit lock file: every package
# (NEST 3.10, Python and all dependencies) is fixed by URL, so nothing is
# solved at build time. The lock is resolved from environment.yml by
# tools/relock.sh.
COPY conda-linux-64.lock conda-linux-64.lock
RUN mamba create --name nest --file conda-linux-64.lock -y && \
    mamba clean --all -y

# Use the environment by default
ENV PATH=/opt/conda/envs/nest/bin:$PATH

WORKDIR /usr/src/app

COPY nest_simulation_cli.py nest_simulation_cli.py
RUN chmod +x nest_simulation_cli.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
