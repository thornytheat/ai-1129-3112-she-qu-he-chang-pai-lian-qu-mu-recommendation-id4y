from pathlib import Path
import json

TITLE='社区合唱排练曲目推荐'
ROLE='社区合唱指挥'
FORM='排练曲目单'
SCENARIO='音域覆盖、谱面角色完备、排练分钟与曲风平衡'
SAMPLE_DATA=Path(__file__).resolve().parents[2]/'sample_data'
CATALOG_FILE=SAMPLE_DATA/'合唱团谱面登记台账.json'
ALIAS_FILE=SAMPLE_DATA/'旧谱名登记表.json'
CASE_FILE=SAMPLE_DATA/'reference_requests.json'
WORKBENCH=Path(__file__).resolve().parents[2]/'workbench'


def read_json(path):
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream,parse_constant=invalid_constant)


def invalid_constant(value):
    raise ValueError(f'JSON 中禁止非有限值 {value}')


def source_records(path=None):
    rows=read_json(path or CATALOG_FILE)
    if not isinstance(rows,list):
        raise ValueError('业务台账应为 JSON 列表')
    return rows


def alias_records(path=None):
    rows=read_json(path or ALIAS_FILE)
    if not isinstance(rows,list):
        raise ValueError('旧谱名登记应为 JSON 列表')
    return rows


def case_records():
    rows=read_json(CASE_FILE)
    if not isinstance(rows,list) or len({row['key'] for row in rows})!=len(rows):
        raise ValueError('样例编号重复或格式错误')
    return rows
