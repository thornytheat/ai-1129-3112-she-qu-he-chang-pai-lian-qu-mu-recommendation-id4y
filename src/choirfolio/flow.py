from dataclasses import dataclass
from itertools import islice

from .rehearsal_brief.service import parse,describe_request
from .score_library.service import snapshot,snapshot_receipt
from .legacy_titles.service import ConfirmationBook,recognize
from .repertoire_neighbors.service import retrieve
from .voice_coverage.service import assess,review_matrix
from .rehearsal_load.service import select,shortlist_tradeoffs,text_baseline
from .conductor_notes.service import trace,evaluate_results
from .settings import alias_records,case_records,source_records

DEFAULT_BOOK=ConfirmationBook()


@dataclass(frozen=True,slots=True)
class EvidenceChain:
    request: object
    view: object
    titles: object
    recall: object
    eligibility: object
    selection: object

    def receipt(self):
        order=self.request
        chosen=self.selection.as_receipt()
        denied=[item.as_receipt() for item in self.eligibility.rejected]
        ruling=trace(order,self.view,self.titles,self.recall,self.eligibility,self.selection)
        comparison=text_baseline(self.eligibility,self.recall,order.top_k)
        scope=review_matrix(self.eligibility)
        details=shortlist_tradeoffs(self.selection)
        return {'audit':ruling,'legacy_titles':self.titles.as_receipt(),'baseline':comparison,
                'rejections':denied,'tradeoffs':details,'review_by_dimension':scope,**chosen}

    def stage(self,name):
        if name=='audit':
            return self.receipt()
        if name in ('recall','eligibility','ranking'):
            return getattr(self,{'ranking':'selection'}.get(name,name)).as_receipt()
        return {'request':lambda:describe_request(self.request),
                'snapshot':lambda:snapshot_receipt(self.view),
                'legacy_titles':lambda:self.titles.as_receipt()}[name]()


def assemble(payload, input_feed, alias_feed, book):
    order=parse(payload)
    yield order
    input_view=snapshot(input_feed,order.as_of)
    yield input_view
    title_view=recognize(order,input_view,alias_feed,book)
    yield title_view
    recalled=retrieve(order,input_view,title_view.resolved_ids)
    yield recalled
    qualified=assess(order,input_view,recalled)
    yield qualified
    yield select(order,qualified)


def run_search(body,data,alias_data=None,book=None):
    return EvidenceChain(*assemble(
        body,data,
        alias_records() if alias_data is None else alias_data,
        DEFAULT_BOOK if book is None else book))


def replay(casebook,feed,cutoff=5):
    if cutoff<1 or cutoff>30 or len(casebook)>60:
        raise ValueError('评估请求超出截位或批量限制')
    outcomes={}
    for sample in casebook:
        payload=sample['request'].copy()
        payload['top_k']=cutoff
        evaluation=run_search(payload,feed)
        outcomes[sample['key']]=evaluation.receipt()
    result=evaluate_results(outcomes,casebook,cutoff)
    result.update(cutoff=cutoff,funnel_by_case={key:case['audit']['counts'] for key,case in outcomes.items()})
    return result


def sample_case(label):
    choices=[entry for entry in case_records() if entry['key']==label]
    if not choices:
        raise KeyError(label)
    return choices[0]


def sample_run(label):
    archived=sample_case(label)
    return run_search(archived['request'],source_records())
