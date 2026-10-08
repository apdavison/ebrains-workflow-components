FROM condaforge/miniforge3

# Create the NEST conda environment with the pinned NEST kernel. The Python
# version is left to the solver, as the conda-forge builds of NEST support
# specific Python versions.
RUN mamba create --name nest -c conda-forge nest-simulator==3.10 -y && \
    mamba clean --all -y

# Use the environment by default
ENV PATH=/opt/conda/envs/nest/bin:$PATH

WORKDIR /usr/src/app

RUN pip install --no-cache-dir cwltool

COPY nest_simulation_cli.py nest_simulation_cli.py
RUN chmod +x nest_simulation_cli.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
