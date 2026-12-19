"""GitHub-native Release discovery and append-only publication.

Only published lite-corpus Releases select the current corpus, ordered by
publication time and Release ID. Local verification precedes writes; an injected
transport supports offline lifecycle tests. No builder imports.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile
import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from .corpus_snapshot import canonical, file_digest, read_json
from .lite_git import require
from .lite_release_package import REPOSITORY, ASSETS, MAX_BYTES, verify_bundle

API = 'https://api.github.com/repos/' + REPOSITORY


class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url=urlsplit(newurl)
        require(url.scheme == 'https' and url.username is None and url.password is None and url.port in (None,443) and url.hostname in ('api.github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'),'Unapproved asset redirect')
        redirected=super().redirect_request(req,fp,code,msg,headers,newurl)
        redirected.remove_header('Authorization')
        return redirected


class TransportBackoff(OSError):
    """Sanitized transient failure; no exception body or credentials retained."""


class GitHubTransport:
    def __init__(self, token=None, *, write=False, clock=time.time):
        self.token=token; self.write=write; self.opener=build_opener(Redirects())
        self.clock=clock; self.not_before=0; self.failures=0; self.request_count=0
        self.rate_limit={}

    def _backoff(self, headers=None):
        headers=headers or {}; now=self.clock(); self.failures+=1
        delay=min(900, 60*2**min(self.failures-1,4))
        retry=headers.get('Retry-After')
        if retry:
            try: delay=max(delay,float(retry))
            except ValueError:
                try: delay=max(delay,parsedate_to_datetime(retry).timestamp()-now)
                except (ValueError,TypeError): pass
        if headers.get('X-RateLimit-Remaining')=='0':
            try: delay=max(delay,float(headers.get('X-RateLimit-Reset','0'))-now+1)
            except ValueError: pass
        self.not_before=now+delay


    def request(self, method, path, *, value=None, data=None, binary=False, upload=False, json_asset=False):
        require((path.startswith('/repos/'+REPOSITORY+'/') or path == '/repos/'+REPOSITORY) and
                not any(x in path.lower() for x in ('..','%2e','%2f','\\')), 'Unconfigured GitHub repository')
        require(method == 'GET' or self.write,'Read-only transport cannot write')
        if self.clock()<self.not_before:raise TransportBackoff('Transport backoff active; retry later')
        url=('https://uploads.github.com' if upload else 'https://api.github.com')+path
        headers={'Accept':'application/octet-stream' if binary else 'application/vnd.github+json',
                 'X-GitHub-Api-Version':'2026-03-10','User-Agent':'ci-v2-lite'}
        if self.token:headers['Authorization']='Bearer '+self.token
        if value is not None:data=canonical(value); headers['Content-Type']='application/json'
        elif data is not None:headers['Content-Type']='application/octet-stream'
        self.request_count+=1
        try:
            with self.opener.open(Request(url,data=data,headers=headers,method=method),timeout=120) as response:
                content_type=response.headers.get('Content-Type','').split(';')[0].lower()
                if binary:
                    require(content_type in ('application/octet-stream','application/gzip','application/x-gzip','application/zip') or
                            (json_asset and content_type=='application/json'),
                            'Binary asset response has incorrect content type')
                else:require(content_type in ('application/json','application/vnd.github+json'),'Invalid GitHub JSON content type')
                raw=response.read(MAX_BYTES+1); require(len(raw)<=MAX_BYTES,'Oversized GitHub response')
                if binary and content_type=='application/json':
                    body=json.loads(raw)
                    require(not (isinstance(body,dict) and {'id','url','name','size'}<=set(body)),'Asset metadata is not downloaded JSON content')
                length=response.headers.get('Content-Length')
                if length is not None:require(len(raw)==int(length),'Interrupted GitHub response')
                self.rate_limit={k:response.headers.get(k) for k in ('X-RateLimit-Remaining','X-RateLimit-Reset')}
                self.failures=0
                return raw if binary else json.loads(raw)
        except HTTPError as error:
            if error.code == 404 and method == 'GET':return None
            if error.code in (403,429) or 500<=error.code<=599:
                self._backoff(error.headers)
                raise TransportBackoff('GitHub rate limit or service unavailable; bounded deferred retry') from None
            raise ValueError(f'GitHub {method} failed with HTTP {error.code}') from None
        except (TimeoutError,ConnectionError) as error:
            self._backoff()
            raise TransportBackoff('GitHub network temporarily unavailable') from None
        except URLError:
            self._backoff()
            raise TransportBackoff('GitHub DNS or TLS temporarily unavailable') from None

    def repository(self):return self.request('GET','/repos/'+REPOSITORY)
    def latest(self):
        selected=None; selected_key=None; seen=set()
        for page in range(1,1001):
            rows=self.request('GET',f'/repos/{REPOSITORY}/releases?per_page=100&page={page}')
            require(isinstance(rows,list) and len(rows)<=100,'Cannot enumerate published Lite Releases')
            for release in rows:
                require(isinstance(release,dict) and type(release.get('id')) is int and release['id']>0
                        and isinstance(release.get('tag_name'),str)
                        and type(release.get('draft')) is bool and type(release.get('prerelease')) is bool,
                        'Invalid Release listing')
                require(release['id'] not in seen,'Incomplete or repeated Release pagination')
                seen.add(release['id'])
                if release['draft']:continue
                published=release.get('published_at')
                require(isinstance(published,str) and bool(published),'Missing Release publication timestamp')
                try:published=datetime.fromisoformat(published.replace('Z','+00:00'))
                except ValueError:raise ValueError('Invalid Release publication timestamp') from None
                require(published.utcoffset() is not None,'Release publication timestamp requires a timezone')
                if release['prerelease'] or not re.fullmatch(r'lite-corpus-[0-9a-f]{64}',release['tag_name']):continue
                key=(published.astimezone(timezone.utc),release['id'])
                if selected_key is None or key>selected_key:selected=release;selected_key=key
            if len(rows)<100:return selected
        raise ValueError('Published Lite Release pagination exhausted')
    def tag(self,tag):
        release=self.request('GET','/repos/'+REPOSITORY+'/releases/tags/'+quote(tag,safe=''))
        if release is not None:return release
        for page in range(1,1001):
            rows=self.request('GET',f'/repos/{REPOSITORY}/releases?per_page=100&page={page}')
            require(isinstance(rows,list),'Cannot enumerate draft Releases')
            matches=[r for r in rows if r['tag_name']==tag]
            require(len(matches)<=1,'Duplicate Release tag')
            if matches:return matches[0]
            if len(rows)<100:return None
        raise ValueError('Draft lookup pagination exhausted')
    def assets(self,rid):
        result=[]
        for page in range(1,1001):
            rows=self.request('GET',f'/repos/{REPOSITORY}/releases/{rid}/assets?per_page=100&page={page}')
            require(isinstance(rows,list),'Cannot enumerate Release assets'); result+=rows
            if len(rows)<100:return result
        raise ValueError('Asset pagination exhausted')
    def download(self,asset):
        require(type(asset.get('id')) is int and asset['id']>0,'Invalid asset ID')
        if 'url' in asset:require(asset['url']==API+'/releases/assets/'+str(asset['id']),'Wrong asset repository')
        raw=self.request('GET',f'/repos/{REPOSITORY}/releases/assets/{asset["id"]}',binary=True,
                         json_asset=asset.get('name','').endswith('.json'))
        require(isinstance(raw,bytes),'Missing asset bytes');return raw
    def create(self,tag,body,commit):
        return self.request('POST',f'/repos/{REPOSITORY}/releases',value={'tag_name':tag,'target_commitish':commit,'name':tag,'body':body,'draft':True,'prerelease':False,'make_latest':'false'})
    def upload(self,rid,name,raw):
        return self.request('POST',f'/repos/{REPOSITORY}/releases/{rid}/assets?name='+quote(name,safe=''),data=raw,upload=True)
    def publish(self,rid):
        # One operation also works when immutability begins at publication.
        return self.request('PATCH',f'/repos/{REPOSITORY}/releases/{rid}',value={'draft':False,'prerelease':False,'make_latest':'false'})


def header(release, *, published):
    require(isinstance(release,dict) and type(release['id']) is int and release['id'] > 0,'Invalid Release identity')
    require(release['url'] == API+'/releases/'+str(release['id']),'Wrong Release repository')
    require(re.fullmatch(r'lite-corpus-[0-9a-f]{64}',release['tag_name']) and not release['prerelease'],'Wrong Release tag or prerelease')
    require(release['draft'] is (not published),'Wrong Release publication state')
    if published:require(bool(release['published_at']),'Missing publication timestamp')
    return release


def asset_map(transport,release):
    rows=transport.assets(release['id']); result={}
    for a in rows:
        require(a['name'] not in result and a['state']=='uploaded' and type(a['id']) is int and a['id']>0,'Duplicate/incomplete Release asset')
        require(a['url'] == API+'/releases/assets/'+str(a['id']),'Wrong asset repository')
        result[a['name']]=a
    return result


def download(transport,release,output,scratch):
    header(release,published=not release['draft'])
    output=Path(output); require(not output.exists(),'Download output exists'); output.mkdir(parents=True)
    assets=asset_map(transport,release)
    require(set(assets)==set(ASSETS)|{'release.json'},'Missing/unexpected Release assets')
    for name in ('release.json',*ASSETS):
        a=assets[name]; require(type(a['size']) is int and 0<a['size']<=MAX_BYTES,'Invalid asset size')
        raw=transport.download(a); require(len(raw)==a['size'],'Truncated Release asset')
        (output/name).write_bytes(raw)
    envelope=verify_bundle(output,scratch)
    require(envelope['tag']==release['tag_name'],'Release tag/package mismatch')
    return envelope


def discover(transport,output,scratch):
    repo=transport.repository();require(repo and repo['full_name']==REPOSITORY,'Configured Lite repository is missing or inaccessible')
    release=transport.latest()
    require(release is not None,'No published corpus: explicit bootstrap required')
    header(release,published=True)
    envelope=download(transport,release,output,scratch)
    return {'release':release,'envelope':envelope}


def body_for(bundle):
    return 'CI V2-Lite corpus package\nrelease.json SHA-256: '+file_digest(Path(bundle)/'release.json')


def publish(transport,bundle,scratch,*,commit,review=None,evidence=None,benchmark=None):
    bundle=Path(bundle); envelope=verify_bundle(bundle,scratch)
    require(re.fullmatch('[0-9a-f]{40}',commit),'Reviewed exact code commit required')
    repo=transport.repository()
    from .lite_public import require_public_repository,verify_public,evaluation_verification
    require_public_repository(repo)
    simulation=getattr(transport,'local_simulation',False) is True and not isinstance(transport,GitHubTransport)
    if not simulation or read_json(Path(bundle)/'validation.json').get('kind')=='lite-public-validation':
        verify_public(bundle,scratch,review=review,simulation=simulation)
        status=read_json(Path(bundle)/'validation.json')['evaluation']['status']
        if status=='AUTHORIZED_ORIGINAL_PUBLIC':
            require(evidence is not None and benchmark is not None,'Authorized evaluated publication needs full evidence')
            evaluation_verification(bundle,evidence,benchmark,scratch)
    body=body_for(bundle); tag=envelope['tag']; parent=envelope['native']['parent']
    def latest_state():
        latest=transport.latest()
        if latest is None:return None
        header(latest,published=True)
        with tempfile.TemporaryDirectory(dir=scratch,prefix='lite-latest-') as tmp:
            current=download(transport,latest,Path(tmp)/'bundle',scratch)
        return latest,current
    def check_baseline(state):
        if envelope['mode']=='bootstrap':require(state is None,'Bootstrap cannot replace an existing current version')
        else:
            require(state is not None and state[1]['native']['version_id']==parent,'Stale or missing latest baseline')
            require(state[1]['native']['build_fingerprint']==envelope['native']['build_fingerprint'],'Explicit future contract migration required')
    def same_published(release):
        header(release,published=True)
        with tempfile.TemporaryDirectory(dir=scratch,prefix='lite-duplicate-') as tmp:
            restored=Path(tmp)/'bundle'; download(transport,release,restored,scratch)
            require(all((restored/n).read_bytes()==(bundle/n).read_bytes() for n in ('release.json',*ASSETS)),'Conflicting published tag/package')
        return {'status':'ALREADY_PUBLISHED','tag':tag,'version_id':envelope['native']['version_id'],'remote_writes':0}
    state=latest_state(); existing=transport.tag(tag)
    if existing is not None and not existing['draft']:return same_published(existing)
    check_baseline(state)
    if existing is None:
        try:existing=transport.create(tag,body,commit)
        except Exception:
            existing=transport.tag(tag)
            if existing is None:raise
    if not existing['draft']:return same_published(existing)
    header(existing,published=False)
    require(existing['body']==body and existing['target_commitish']==commit,'Conflicting draft identity/code commit')
    expected=set(ASSETS)|{'release.json'}; uploaded=asset_map(transport,existing)
    require(set(uploaded)<=expected,'Unexpected draft assets')
    for name in ('release.json',*ASSETS):
        raw=(bundle/name).read_bytes()
        if name in uploaded:
            require(transport.download(uploaded[name])==raw,'Conflicting draft asset; retained for inspection')
        else:
            try:transport.upload(existing['id'],name,raw)
            except Exception:
                refreshed=asset_map(transport,existing)
                if name not in refreshed or transport.download(refreshed[name])!=raw:raise
    # Verify actual stored bytes, not upload acknowledgements or metadata digests.
    with tempfile.TemporaryDirectory(dir=scratch,prefix='lite-upload-check-') as tmp:
        restored=Path(tmp)/'bundle'; download(transport,existing,restored,scratch)
        require(all((restored/n).read_bytes()==(bundle/n).read_bytes() for n in expected),'Uploaded bytes differ')
    check_baseline(latest_state())
    fresh=transport.tag(tag)
    require(fresh and fresh['id']==existing['id'] and fresh['body']==body,'Release changed before publication')
    if not fresh['draft']:return same_published(fresh)
    try:transport.publish(existing['id'])
    except Exception:
        fresh=transport.tag(tag)
        if fresh is None or fresh['draft']:raise
        same_published(fresh)
    final=transport.tag(tag); require(final is not None,'Published Release not found');same_published(final)
    latest=latest_state()
    require(latest is not None and latest[0]['id']==final['id'],'Published identity is not authoritative latest')
    return {'status':'PUBLISHED','tag':tag,'version_id':envelope['native']['version_id'],
        'immutability':'PLATFORM_ENFORCED' if final.get('immutable') is True else 'PROJECT_CONVENTION_NOT_PLATFORM_VERIFIED'}
