"""Summarize exact measurement and release changes between two sealed reports."""

MEASUREMENT=('used_reference','state')
POLICY=('reference','ratio','scale')


def evidence_diff(first,second):
    older={record['check']:record for record in first['checks']}
    newer={record['check']:record for record in second['checks']}
    agenda=[*older,*(key for key in newer if key not in older)]
    parity=[]
    for name in agenda:
        left,right=older.get(name),newer.get(name)
        if left is None:
            mode='added'
        elif right is None:
            mode='removed'
        elif any(left[field]!=right[field] for field in POLICY):
            mode='changed_specification'
        elif any(left[field]!=right[field] for field in MEASUREMENT):
            mode='changed_result'
        else:
            mode='same_result'
        parity.append({'check':name,'outcome':mode,'first':left,'second':right})
    return {
        'sources':[{key:reply[key] for key in ('order','fixture','disc','revision','reference')} for reply in (first,second)],
        'observations_equal':first['observations']==second['observations'],
        'checks':parity,
    }
