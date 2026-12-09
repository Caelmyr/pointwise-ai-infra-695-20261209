from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from aperture_ratio.archive import Warehouse
from aperture_ratio.dispatch.bench import Bench
from aperture_ratio.dispatch.workload import card, command, load, mount, tender


CONSTANT=((2,2),(2,2),(2,2))


class Lab(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db=Path(folder.name)/'saved.sqlite'
        self.reopen()

    def reopen(self):
        self.store=Warehouse(self.db)
        self.addCleanup(self.store.db.close)
        self.bench=Bench(self.store)

    def supp(self,*packets):
        return [self.bench.dispatch(paper) for paper in packets]

    def call(self,op,**fields):
        return self.bench.dispatch({'op':op,**fields})

    def action(self,op,order='lane',**kwargs):
        return self.supp(command(op,order,**kwargs))[0]

    def stock(self,run='lane',fixture='ring',disc='disco',raw=CONSTANT,ref=(1,3),criteria=None):
        required=criteria if criteria is not None else [card('main',('3/4','5/4'))]
        return self.supp(load(disc,raw),mount(fixture,disc,ref),tender(run,(fixture,),required))
