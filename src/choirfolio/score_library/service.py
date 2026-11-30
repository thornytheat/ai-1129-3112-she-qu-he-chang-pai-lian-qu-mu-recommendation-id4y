from .mapping import materialize


def snapshot(entries,when):
    if not isinstance(entries,(tuple,list)) or len(entries)>5000:
        raise ValueError('台账必须是最多 5000 条的列表')
    current=materialize(entries,when)
    current.assert_unique()
    return current


def snapshot_receipt(state):
    rows=[]
    issues=[]
    for rehearsal_pick in state.rows:
        rows.append(dict(id=rehearsal_pick.key,title=rehearsal_pick.title,revision=rehearsal_pick.revision,group=rehearsal_pick.group,published_at=rehearsal_pick.published.isoformat()))
    for rehearsal_pick in state.isolated:
        issues.append(dict(id=rehearsal_pick.key,reason=rehearsal_pick.reason))
    return dict(records=rows,issues=issues,visible=len(rows),isolated=len(issues),stamp=state.stamp)


def reconcile_snapshots(previous,new):
    union={}
    for side,container in enumerate((previous,new)):
        for score_sheet in container.rows:
            union.setdefault(score_sheet.key,[None,None])[side]=score_sheet
    changes={'added':[],'removed':[],'updated':[],'stable':[]}
    for key,(previous_row,new_row) in sorted(union.items()):
        operation='added' if previous_row is None else 'removed' if new_row is None else 'stable' if previous_row==new_row else 'updated'
        changes[operation].append(key)
    return dict(changes,old_stamp=previous.stamp,new_stamp=new.stamp)
