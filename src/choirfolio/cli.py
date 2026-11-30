import argparse
import json
import sys

from .settings import TITLE,alias_records,case_records,read_json,source_records
from .flow import DEFAULT_BOOK,replay,run_search,sample_case
from .rehearsal_brief.contracts import RequestError
from .rehearsal_brief.service import parse
from .score_library.service import snapshot
from .legacy_titles.service import confirm_resolution

STAGES=('request','snapshot','legacy_titles','recall','eligibility','ranking','audit')


def parser():
    arguments=argparse.ArgumentParser(description=TITLE)
    commands=arguments.add_subparsers(dest='command',required=True)
    commands.add_parser('cases',help='列出内置单据')
    search=commands.add_parser('search',help='运行单据并输出业务复核单')
    search.add_argument('case',nargs='?',default='primary')
    search.add_argument('--stage',choices=STAGES,default='audit')
    search.add_argument('--ledger',help='指定业务台账 JSON')
    inspect=commands.add_parser('inspect',help='从外部 JSON 读取查询表单')
    inspect.add_argument('request')
    inspect.add_argument('--ledger',help='指定业务台账 JSON')
    inspect.add_argument('--stage',choices=STAGES,default='audit')
    assess=commands.add_parser('evaluate',help='与过滤后的关键词基线比较')
    assess.add_argument('--cutoff',type=int,default=5)
    assess.add_argument('--ledger',help='指定业务台账 JSON')
    confirm=commands.add_parser('confirm',help='确认旧谱名认领（同查询单重试时锁定）')
    confirm.add_argument('request')
    confirm.add_argument('--alias',required=True)
    confirm.add_argument('--provenance')
    confirm.add_argument('--score',required=True,dest='score_id')
    confirm.add_argument('--ledger',help='指定业务台账 JSON')
    return arguments


def execute(options):
    if options.command=='cases':
        return [{key:entry[key] for key in ('key','label','request')} for entry in case_records()]
    source=source_records(getattr(options,'ledger',None))
    aliases=alias_records()
    if options.command=='evaluate':
        return replay(case_records(),source,options.cutoff)
    if options.command=='confirm':
        body=read_json(options.request)
        ticket=parse(body)
        view=snapshot(source,ticket.as_of)
        sheet_id=confirm_resolution(ticket,view,aliases,DEFAULT_BOOK,
                                    options.alias,options.provenance,options.score_id)
        return {'sheet_id':sheet_id,'status':'已确认',
                'alias':options.alias,'provenance':options.provenance,'score_id':options.score_id}
    request=read_json(options.request) if options.command=='inspect' else sample_case(options.case)['request']
    return run_search(request,source,aliases,DEFAULT_BOOK).stage(options.stage)


def main(argv=None):
    options=parser().parse_args(argv)
    try:
        report=execute(options)
    except RequestError as error:
        print(json.dumps({'code':'REQUEST_INVALID','fields':error.errors},ensure_ascii=False),file=sys.stderr)
        return 2
    except (ValueError,KeyError,OSError) as error:
        print(json.dumps({'code':'OPERATION_FAILED','reason':str(error)},ensure_ascii=False),file=sys.stderr)
        return 2
    print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    return 0


if __name__=='__main__':
    sys.exit(main())
