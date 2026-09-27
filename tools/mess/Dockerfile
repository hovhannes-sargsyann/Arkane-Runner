FROM condaforge/miniforge3:latest

RUN conda install -y -c auto-mech mess mkl && conda clean -afy
WORKDIR /work
ENTRYPOINT ["mess"]
