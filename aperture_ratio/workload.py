"""Run the public synthetic optical-work generator."""

from .dispatch.workload import run

if __name__=='__main__':
    raise SystemExit(run())
