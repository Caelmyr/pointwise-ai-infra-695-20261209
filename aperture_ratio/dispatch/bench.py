"""Order preview, real fixture claiming, and immutable report recall."""

from ..archive import evidence_diff
from ..meter import Band, Capture, Check, Order, Paired, Rejected, array, check, integer, label, marginal_result, real, revision


def evaluate(store, order):
    """Compute every currently claimable fixture's live proposal.

    Each proposal uses the fixture's registered physical interval and the
    latest captured revision of its bound disc.  The paired sufficient totals
    are returned alongside the proposals so sealing can preserve the exact
    original joint evidence.  Views never reserve a fixture.
    """
    entries = []
    proofs = {}
    evidence = {}  # disc -> (latest Capture, Paired), shared by co-located fixtures
    for identity in order.fixtures:
        fixture = store.fixture(identity)
        if fixture['holder'] is not None:
            continue
        if fixture['disc'] not in evidence:
            source = store.sample(fixture['disc'])
            evidence[fixture['disc']] = (source, Paired.capture(source.pairs))
        source, samples = evidence[fixture['disc']]
        domain = Band.from_input(fixture['reference'], 'reference', positive=True)
        entries.append({'fixture': identity, 'disc': source.disc, 'revision': source.revision,
                        'reference': domain.document(), 'observations': samples.observations(),
                        'checks': [check(samples, domain, criterion) for criterion in order.checks]})
        proofs[identity] = samples.proof()
    return entries, proofs


def available(store, order):
    entries, _ = evaluate(store, order)
    return entries


def qualified(proposal):
    return sum(item['state'] == 'qualified' for item in proposal['checks'])


def choose(order, candidates):
    """Pick one currently available fixture maximizing qualified checks.

    Ties honor an effective ``prefer`` naming a tied available fixture;
    otherwise policy ``first`` keeps recorded order and ``any`` permits any
    tied alternative (the deterministic recorded-order choice is valid for
    both).  Returns None when no candidate qualifies any check.
    """
    scored = [(qualified(entry), position, entry)
              for position, entry in enumerate(candidates)]
    best = max((count for count, _, _ in scored), default=0)
    if best <= 0:
        return None
    tied = [(position, entry) for count, position, entry in scored if count == best]
    if order.preference is not None:
        for _, entry in tied:
            if entry['fixture'] == order.preference:
                return entry
    return tied[0][1]


class Bench:
    def __init__(self,store):
        self.store=store
        commands=('capture','fixture','take','order','preview','seal','receipt','audit','audit_many','inventory','sample','verify','compare','support','projection','slice','revisions','activity','position')
        self.handle={verb:getattr(self,verb) for verb in commands}

    def dispatch(self,data):
        if not isinstance(data,dict):
            raise Rejected('message','command')
        verb=data.get('op')
        if not isinstance(verb,str) or verb not in self.handle:
            raise Rejected('operation','op')
        with self.store.transaction():
            return self.handle[verb](data)

    def capture(self,data):
        return self.store.capture(Capture.read(data))

    def fixture(self,data):
        fixture=label(data.get('fixture'),'fixture')
        disc=label(data.get('disc'),'disc')
        domain=Band.from_input(data.get('reference'),'reference',positive=True)
        return self.store.register(fixture,disc,domain)

    def take(self,data):
        return self.store.claim(label(data.get('fixture'),'fixture'),'@external')

    def order(self,data):
        return self.store.request(Order.read(data))

    def preview(self,data):
        order=self.store.order(label(data.get('order'),'order'))
        published,_=self.store.read(order.name)
        if published is not None:
            return published
        entries,_=evaluate(self.store,order)
        preferred=choose(order,entries)
        self.store.store_preview(order.name,preferred)
        return {'order':order.name,'proposed':preferred,'fixtures':entries}

    def seal(self,data):
        order=self.store.order(label(data.get('order'),'order'))
        published,_=self.store.read(order.name)
        if published is not None:
            # Repeated sealing returns the exact original paper; the order
            # never spends a fixture twice.
            return published
        # Decide as of the signing site: current claim status and the latest
        # captured revision of each bound disc, never a stale preview.
        entries,proofs=evaluate(self.store,order)
        selected=choose(order,entries)
        if selected is None:
            return {'order':order.name,'state':'open','reason':'no_qualified_fixture'}
        self.store.claim(selected['fixture'],order.name)
        report={'order':order.name,'state':'sealed',**selected}
        self.store.seal(order.name,report,source=proofs[selected['fixture']])
        return report

    def receipt(self,data):
        order=self.store.order(label(data.get('order'),'order'))
        published,_=self.store.read(order.name)
        return {'order':order.name,'receipt':published}

    def sealed(self,data):
        identity=label(data.get('order'),'order')
        self.store.order(identity)
        publication,proof=self.store.read(identity)
        if publication is None:
            raise Rejected('not_sealed','order')
        return publication,proof

    def audit_result(self,publication,proof,current):
        # Audits always keep the fixture's originally registered reference
        # interval as the physical source; the audit's own reference band is
        # intersected with it by Check.actual inside check().
        original_domain=Band.from_input(publication['reference'],'reference',positive=True)
        source={name:publication[name] for name in ('order','fixture','disc','revision')}
        if proof is not None:
            # Full paper: the preserved paired sufficient totals reconstruct
            # the exact joint region and answer a brand-new policy.
            moments=Paired.archive(proof)
            return {**source,**check(moments,original_domain,current)}
        # Summary-only legacy paper: marginals cannot reconstruct the joint
        # direction.  Exact original conditions repeat the stored verdict;
        # any fresh condition lacks evidence and stays pending for checking.
        supported=current.actual(original_domain)
        reading={**current.document(),'used_reference':supported.document() if supported else None,'state':'pending'}
        for old in publication['checks']:
            if all(old[field]==reading[field] for field in ('ratio','reference','scale')):
                reading['state']=old['state']
                break
        return {**source,**reading}

    def audit(self,data):
        publication,proof=self.sealed(data)
        return self.audit_result(publication,proof,Check.read({**data,'check':'audit'}))

    def audit_many(self,data):
        publication,proof=self.sealed(data)
        plan=array(data.get('checks'),1,32,'checks')
        requests=[Check.read(item) for item in plan]
        return {'order':publication['order'],'checks':[self.audit_result(publication,proof,item) for item in requests]}

    def inventory(self,data):
        disc=label(data['disc'],'disc') if 'disc' in data else None
        return {'fixtures':self.store.inventory(disc)}

    def sample(self,data):
        disc=label(data.get('disc'),'disc')
        requested=revision(data['revision']) if 'revision' in data else None
        result=self.store.sample(disc,requested)
        state=Paired.capture(result.pairs)
        return {'disc':disc,'revision':result.revision,**state.observations()}

    def projection(self,data):
        fixture=self.store.fixture(label(data.get('fixture'),'fixture'))
        specimen=self.store.sample(fixture['disc'])
        band=Band.from_input(fixture['reference'],'reference',positive=True)
        if 'reference' in data:
            band=band.intersect(Band.from_input(data['reference'],'reference',positive=True))
        scale=real(data.get('scale',1),'scale')
        if not 0<scale<=1_000_000:
            raise Rejected('scale','scale')
        return {'fixture':fixture['fixture'],'disc':specimen.disc,'revision':specimen.revision,
                **marginal_result(Paired.capture(specimen.pairs),band,scale)}

    def slice(self,data):
        disc=label(data.get('disc'),'disc')
        requested=revision(data['revision']) if 'revision' in data else None
        source=self.store.sample(disc,requested)
        lo,hi=(integer(i,0,len(source.pairs),'range') for i in array(data.get('range'),2,2,'range'))
        if hi-lo<2 or hi-lo>256:
            raise Rejected('range','range')
        excerpt=source.pairs[lo:hi]
        return {'disc':disc,'revision':source.revision,'range':[lo,hi],'pairs':list(map(list,excerpt)),
                'observations':Paired.capture(excerpt).observations()}

    def revisions(self,data):
        disc=label(data.get('disc'),'disc')
        history=self.store.revisions(disc)
        if not history:
            raise Rejected('unknown_capture','disc')
        return {'disc':disc,'latest_revision':history[0]['revision'],'revisions':history}

    def activity(self,data):
        fixture=label(data['fixture'],'fixture') if 'fixture' in data else None
        if fixture is not None:
            self.store.fixture(fixture)
        return {'issued':self.store.activity(fixture)}

    def position(self,data):
        order=self.store.order(label(data.get('order'),'order'))
        paper,_=self.store.read(order.name)
        slots=[]
        for name in order.fixtures:
            fixture=self.store.fixture(name)
            status='ready' if fixture['holder'] is None else 'taken'
            slots.append({**fixture,'availability':status})
        return {'order':order.name,'state':'sealed' if paper is not None else 'open',
                'adopted':paper['fixture'] if paper is not None else None,'fixtures':slots}

    def support(self,data):
        fixture=self.store.fixture(label(data.get('fixture'),'fixture'))
        specimen=self.store.sample(fixture['disc'])
        domain=Band.from_input(fixture['reference'],'reference',positive=True)
        if 'reference' in data:
            domain=domain.intersect(Band.from_input(data['reference'],'reference',positive=True))
        return {**fixture,'revision':specimen.revision,'requested_range':domain.document() if domain else None,
                **Paired.capture(specimen.pairs).observations()}

    def compare(self,data):
        left=self.store.order(label(data.get('left'),'left'))
        right=self.store.order(label(data.get('right'),'right'))
        before,_=self.store.read(left.name)
        after,_=self.store.read(right.name)
        if before is None or after is None:
            raise Rejected('not_sealed','order')
        return evidence_diff(before,after)

    def verify(self,data):
        publication,proof=self.sealed(data)
        record=self.store.fixture(publication['fixture'])
        order=self.store.order(publication['order'])
        issues=[]
        if record['holder']!=order.name or record['disc']!=publication['disc']:
            issues.append('fixture_disagrees')
        if record['reference']!=publication['reference']:
            issues.append('reference_disagrees')
        proposed=[criterion.document() for criterion in order.checks]
        issued=[{name:item[name] for name in ('check','ratio','reference','scale')} for item in publication['checks']]
        if proposed!=issued:
            issues.append('checks_disagree')
        domain=Band.from_input(publication['reference'],'reference',positive=True)
        for entry,criterion in zip(publication['checks'],order.checks):
            expected=criterion.actual(domain)
            interval=expected.document() if expected is not None else None
            if interval!=entry['used_reference']:
                issues.append('effective_reference_disagrees')
                break
        if proof is not None:
            reading=self.store.sample(publication['disc'],publication['revision'])
            verified=Paired.capture(reading.pairs)
            if verified.proof()!=proof or verified.observations()!=publication['observations']:
                issues.append('paired_evidence_disagrees')
            if [check(verified,domain,criterion) for criterion in order.checks]!=publication['checks']:
                issues.append('calculated_checks_disagree')
        return {'order':order.name,'state':'inconsistent' if issues else 'consistent',
                'evidence':'joint' if proof is not None else 'summary','issues':issues}
