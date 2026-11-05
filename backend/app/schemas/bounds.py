import math
from typing import Annotated
from pydantic import AfterValidator

def parse_bbox(value: str):
    try:
        values = tuple(float(n) for n in value.split(','))
    except (ValueError,AttributeError) as exc:
        raise ValueError('bbox 应为 west,south,east,north') from exc
    if len(values)!=4 or not all(math.isfinite(n) for n in values):raise ValueError('bbox 需要四个有限坐标')
    w,s,e,n=values
    if not (-180<=w<=180 and -180<=e<=180 and -90<=s<n<=90) or w==e:raise ValueError('bbox 经纬度范围无效')
    return values


def valid_bbox(value):
    parse_bbox(value)
    return value

BBox = Annotated[str, AfterValidator(valid_bbox)]
