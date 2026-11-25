"""Validated agent messages, attachments and model/account inputs."""
import base64
import binascii
from typing import Literal
from urllib.parse import urlsplit
from pydantic import Field, SecretStr, field_validator
from app.schemas.spatial import StrictModel, Polygon, Filters
from app.schemas.bounds import BBox

class ModelConfig(StrictModel):
    id: int | None = Field(default=None,ge=1)
    base_url: str = Field(min_length=8, max_length=500)
    model: str = Field(min_length=1, max_length=160)
    api_key: SecretStr | None = Field(default=None)
    provider:Literal['openai','deepseek','anthropic','gemini','qwen','moonshot','zhipu','ollama','generic']|None=None
    protocol: Literal['chat', 'responses'] = 'chat'
    send_reasoning: bool = False
    @field_validator('base_url')
    @classmethod
    def endpoint(cls, value):
        value = value.strip().rstrip('/')
        p = urlsplit(value)
        if p.scheme not in {'https', 'http'} or not p.hostname or p.username or p.password or p.query or p.fragment:
            raise ValueError('请填写有效的 HTTP(S) API 基础地址，不包含密钥或查询参数')
        return value
    @field_validator('model')
    @classmethod
    def model_name(cls, value):
        if not value.strip(): raise ValueError('模型名称不能为空')
        return value.strip()

class Message(StrictModel):
    role: Literal['user', 'assistant']
    content: str = Field(max_length=6000)

class Attachment(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    kind: Literal['text','image','pdf']
    content: str = Field(min_length=1, max_length=1400000)
    @field_validator('content')
    @classmethod
    def validate_content(cls, value, info):
        kind = info.data.get('kind')
        if kind == 'text':
            if len(value) > 24000: raise ValueError('文本附件最多 24000 字符')
            return value
        header, sep, encoded = value.partition(',')
        allowed = {'data:image/png;base64','data:image/jpeg;base64','data:image/webp;base64'} if kind == 'image' else {'data:application/pdf;base64'}
        if not sep or header not in allowed: raise ValueError('附件格式不支持')
        try: data = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error): raise ValueError('附件编码无效') from None
        if len(data)>1024*1024: raise ValueError('单个附件最多 1 MiB')
        valid = (header.startswith('data:image/png') and data.startswith(b'\x89PNG\r\n\x1a\n') or
                 header.startswith('data:image/jpeg') and data.startswith(b'\xff\xd8\xff') or
                 header.startswith('data:image/webp') and data.startswith(b'RIFF') and data[8:12]==b'WEBP' or
                 header.startswith('data:application/pdf') and data.startswith(b'%PDF-'))
        if not valid: raise ValueError('附件内容与格式不符')
        return value

class Chat(StrictModel):
    bbox: BBox | None = None
    text: str = Field(min_length=1, max_length=2000)
    history: list[Message] = Field(default_factory=list, max_length=16)
    geometry: Polygon | None = None
    effort: Literal['low', 'medium', 'high'] = 'medium'
    attachments: list[Attachment] = Field(default_factory=list, max_length=4)

class QueryArgs(Filters):
    use_region: bool | None = None
    limit: Literal[100] = 100
    offset: Literal[0] = 0

class Account(StrictModel):
    username:str=Field(min_length=3,max_length=80,pattern=r'^[A-Za-z0-9_\-\u4e00-\u9fff]+$')
    password:SecretStr=Field(min_length=8,max_length=200)
