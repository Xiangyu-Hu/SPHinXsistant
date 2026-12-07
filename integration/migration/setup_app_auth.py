"""Temporary Setup App credentials. No network or credential reads at import.

Only app_check is permitted before the Owner's installation authorization.
Credentials stay in process memory; evidence contains allowlisted metadata only.
"""
from __future__ import annotations
import base64
import datetime as dt
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

APP_ID = 5923576
APP_NAME = 'SPHinXsistant-Repository-Setup'
APP_OWNER = 'XiangruZhang007'
APP_OWNER_ID = 239840087
REPOSITORY = 'Xiangyu-Hu/SPHinXsistant'
REPOSITORY_ID = 1375879845
OWNER_ID = 37415154
PERMISSIONS = {'administration':'write','actions_variables':'write','secrets':'write',
              'environments':'write','actions':'read','contents':'read','metadata':'read'}
# PERMISSIONS retains the historical installation profile for old evidence.
# Only this explicitly reviewed Contents transition is accepted, never a subset
# or arbitrary new permission granted to an installation.
UPGRADED_PERMISSIONS = {**PERMISSIONS, 'contents':'write'}
OPERATION_PERMISSIONS = {
    # Complete ruleset inspection must expose bypass_actors, which GitHub only
    # returns with ruleset write access. Inspect itself still performs GET only.
    'inspect': {'administration':'write','actions_variables':'read','secrets':'read',
                'actions':'read','contents':'read','metadata':'read'},
    'variables': {'actions_variables':'write','metadata':'read'},
    'environments': {'administration':'write','metadata':'read'},
    'rulesets': {'administration':'write','metadata':'read'},
    'immutable_releases': {'administration':'write','metadata':'read'},
    'secrets': {'secrets':'write','metadata':'read'},
    'branch_cutover': {'administration':'write','contents':'write','metadata':'read'},
}
USE_CONFIRMATION = 'USE SETUP INSTALLATION '+REPOSITORY
CUTOVER_CONFIRMATION = 'CUTOVER main TO legacy-backup AND next-integration TO main IN '+REPOSITORY

class AuthError(Exception): pass
class AuthHttpError(AuthError):
    def __init__(self, status):
        self.status=status
        super().__init__('SETUP_HTTP_'+str(status))

def require(ok, reason):
    if not ok: raise AuthError(reason)

def permission_profile(value):
    require(isinstance(value,dict) and value in (PERMISSIONS,UPGRADED_PERMISSIONS),
            'UNEXPECTED_SETUP_PERMISSION_PROFILE; no automatic escalation')
    return dict(value)

def permits(granted, requested):
    levels={'read':1,'write':2}
    return all(level in levels and granted.get(name) in levels
               and levels[granted[name]]>=levels[level] for name,level in requested.items())

def required_permissions(operation):
    require(operation in OPERATION_PERMISSIONS,'UNKNOWN_SETUP_OPERATION')
    return dict(OPERATION_PERMISSIONS[operation])

def outside_workspace(path):
    path=Path(path).resolve()
    workspace=Path(__file__).resolve().parents[2]
    require(not path.is_relative_to(workspace),'SETUP_KEY_MUST_STAY_OUTSIDE_WORKSPACES')
    for parent in path.parents:
        require(not ((parent/'.git').is_file() or (parent/'.git/HEAD').exists()
                    or (parent/'.integration-git/HEAD').exists()),
                'SETUP_KEY_MUST_STAY_OUTSIDE_WORKSPACES')

class KeySigner:
    """Consume an explicit private FD/path; never copy a key to a temporary file."""
    def __init__(self, *, path=None, fd=None, clock=time.time):
        require((path is None)!=(fd is None),'EXACTLY_ONE_SETUP_KEY_SOURCE_REQUIRED')
        self.clock=clock; self.key=bytearray()
        owned=None
        try:
            if path is not None:
                require(Path(path).is_absolute(),'ABSOLUTE_SETUP_KEY_PATH_REQUIRED')
                outside_workspace(path)
                owned=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            else:
                require(type(fd) is int and fd>2,'INVALID_SETUP_KEY_FD')
                owned=os.dup(fd)
            info=os.fstat(owned)
            require(stat.S_ISREG(info.st_mode) or stat.S_ISFIFO(info.st_mode),'INVALID_SETUP_KEY_SOURCE')
            if stat.S_ISREG(info.st_mode):
                require(stat.S_IMODE(info.st_mode)==0o600 and info.st_uid==os.getuid(),'SETUP_KEY_REQUIRES_OWNER_0600')
                outside_workspace(Path('/proc/self/fd/'+str(owned)).resolve())
                raw=os.pread(owned,4097,0)
            else:raw=os.read(owned,4097)
            require(0<len(raw)<=4096 and b'PRIVATE KEY' in raw,'INVALID_OR_OVERSIZED_SETUP_KEY')
            self.key.extend(raw)
            del raw
        except AuthError:raise
        except Exception:raise AuthError('SETUP_KEY_INPUT_FAILED') from None
        finally:
            if owned is not None:os.close(owned)

    def jwt(self):
        require(bool(self.key),'SETUP_SIGNER_CLOSED')
        def b64(value):return base64.urlsafe_b64encode(value).rstrip(b'=')
        stamp=int(self.clock())
        signing=b64(b'{"alg":"RS256","typ":"JWT"}')+b'.'+b64(json.dumps(
            {'iat':stamp-60,'exp':stamp+300,'iss':str(APP_ID)},separators=(',',':')).encode())
        read_fd,write_fd=os.pipe()
        try:
            # <= PIPE_BUF: write completes before OpenSSL consumes the inherited FD.
            require(len(self.key)<=os.fpathconf(write_fd,'PC_PIPE_BUF'),'SETUP_KEY_PIPE_LIMIT')
            os.write(write_fd,self.key);os.close(write_fd);write_fd=-1
            try:
                result=subprocess.run(['openssl','dgst','-sha256','-sign','/dev/fd/'+str(read_fd)],
                    input=signing,pass_fds=(read_fd,),capture_output=True,timeout=15)
            except Exception:raise AuthError('SETUP_SIGNING_FAILED') from None
            require(result.returncode==0,'SETUP_SIGNING_FAILED')
            return (signing+b'.'+b64(result.stdout)).decode()
        finally:
            os.close(read_fd)
            if write_fd!=-1:os.close(write_fd)

    def close(self):
        for index in range(len(self.key)):self.key[index]=0
        self.key.clear()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Transport:
    """Fixed HTTPS host, no redirects, retries, credential logging or raw errors."""
    def request(self, method, path, credential=None, body=None):
        require(path.startswith('/') and not path.startswith('//') and '#' not in path,'INVALID_SETUP_API_PATH')
        headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10',
                 'User-Agent':'SPHinXsistant-temporary-setup'}
        if credential:headers['Authorization']='Bearer '+credential
        if body is not None:headers['Content-Type']='application/json'
        request=Request('https://api.github.com'+path,method=method,headers=headers,
                        data=json.dumps(body).encode() if body is not None else None)
        try:
            with build_opener(NoRedirect()).open(request,timeout=30) as response:
                raw=response.read(4*1024*1024+1)
            require(len(raw)<=4*1024*1024,'SETUP_RESPONSE_LIMIT')
            return json.loads(raw) if raw else None
        except HTTPError as error:raise AuthHttpError(error.code) from None
        except AuthError:raise
        except Exception:raise AuthError('SETUP_TRANSPORT_FAILED') from None

def check_app(raw):
    require(raw.get('id')==APP_ID and raw.get('name')==APP_NAME
        and raw.get('owner',{}).get('login')==APP_OWNER
        and raw.get('owner',{}).get('id')==APP_OWNER_ID,'SETUP_APP_IDENTITY_MISMATCH')
    permissions=permission_profile(raw.get('permissions'))
    require(raw.get('events')==[],'UNEXPECTED_SETUP_APP_EVENTS')
    slug=raw.get('slug','')
    require(re.fullmatch('[a-z0-9-]+',slug) and raw.get('html_url')=='https://github.com/apps/'+slug,
            'UNEXPECTED_SETUP_APP_URL')
    return {'id':APP_ID,'name':APP_NAME,'owner':{'id':APP_OWNER_ID,'login':APP_OWNER},
            'slug':slug,'html_url':raw['html_url'],'permissions':permissions,'events':[]}

def check_repository(raw):
    require(raw.get('id')==REPOSITORY_ID and raw.get('full_name')==REPOSITORY
        and raw.get('owner',{}).get('id')==OWNER_ID,'SETUP_REPOSITORY_SCOPE_MISMATCH')

def check_installation(raw, expected_id=None):
    require(type(raw.get('id')) is int and raw['id']>0 and
        (expected_id is None or raw['id']==expected_id),'SETUP_INSTALLATION_ID_MISMATCH')
    require(raw.get('app_id')==APP_ID and raw.get('account',{}).get('id')==OWNER_ID
        and raw.get('account',{}).get('login')=='Xiangyu-Hu','SETUP_INSTALLATION_IDENTITY_MISMATCH')
    require(raw.get('repository_selection')=='selected','SETUP_SELECTED_REPOSITORY_REQUIRED')
    require('suspended_at' in raw and raw['suspended_at'] is None,'SETUP_INSTALLATION_SUSPENDED_OR_UNKNOWN')
    permission_profile(raw.get('permissions'))
    return raw['id']

class SetupSession:
    def __init__(self, signer, *, transport=None, clock=time.time,
                 authorization=None, installation_id=None):
        self.signer=signer;self.http=transport or Transport();self.clock=clock
        self.authorization=authorization;self.installation_id=installation_id
        self._credential=None;self._expires=0;self._closed=False
        self.registered_permissions=None;self.installation_permissions=None
        self._credential_operation=None;self._credential_permissions=None

    def _app(self,method,path,body=None):
        require(not self._closed,'SETUP_SESSION_CLOSED')
        credential=self.signer.jwt()
        try:return self.http.request(method,path,credential,body)
        finally:del credential

    def app_check(self):
        app=check_app(self._app('GET','/app'))
        # GET /app has no documented visibility field. Unauthenticated app lookup
        # independently verifies public availability; never infer it from html_url.
        public=check_app(self.http.request('GET','/apps/'+app['slug']))
        require(public==app,'SETUP_PUBLIC_METADATA_MISMATCH')
        return {'status':'PASS','verified_at':dt.datetime.now(dt.timezone.utc).isoformat(),
            'app':app,'visibility':'public',
            'visibility_verification':'Unauthenticated GET /apps/{verified_slug}',
            'installation_url':app['html_url']+'/installations/new',
            'webhook_and_oauth_settings':'User-reported disabled; GET /app does not expose these switches',
            'destination_access':'NOT EXECUTED','installation_credentials':'NOT EXECUTED'}

    def discover(self):
        require(self.authorization==USE_CONFIRMATION,'INSTALLATION_ACCESS_AUTHORIZATION_REQUIRED')
        app=check_app(self._app('GET','/app'))
        try:raw=self._app('GET','/repos/'+REPOSITORY+'/installation')
        except AuthHttpError as error:
            if error.status==404:raise AuthError('SETUP_INSTALLATION_UNAVAILABLE; absent or inaccessible') from None
            raise
        found=check_installation(raw,self.installation_id)
        exact=self._app('GET','/app/installations/'+str(found))
        check_installation(exact,found)
        require(exact['permissions']==raw['permissions'],'SETUP_INSTALLATION_CHANGED_DURING_DISCOVERY')
        require(permits(app['permissions'],exact['permissions']),
                'INSTALLATION_PERMISSION_EXCEEDS_REGISTRATION')
        self.registered_permissions=dict(app['permissions'])
        self.installation_permissions=dict(exact['permissions'])
        self.installation_id=found
        return found

    def _revoke(self,credential):
        try:self.http.request('DELETE','/installation/token',credential)
        except AuthHttpError as error:
            if error.status!=401:raise AuthError('SETUP_TOKEN_REVOCATION_UNVERIFIED; wait for expiry') from None
        except Exception:raise AuthError('SETUP_TOKEN_REVOCATION_UNVERIFIED; wait for expiry') from None

    def _scope_audit(self):
        # JWT installation metadata exposes selected/all, not selected membership.
        # A metadata-only discovery credential (no administration) is necessary
        # to observe the FULL grant. Never mistake a narrowed token for that grant.
        raw=self._app('POST','/app/installations/'+str(self.installation_id)+'/access_tokens',
                      {'permissions':{'metadata':'read'}})
        credential=raw.get('token')
        require(isinstance(credential,str) and credential,'SETUP_AUDIT_CREDENTIAL_MISSING')
        try:
            require(raw.get('permissions')=={'metadata':'read'},'SETUP_AUDIT_PERMISSION_MISMATCH')
            rows=self.http.request('GET','/installation/repositories?per_page=100&page=1',credential)
            require(rows.get('total_count')==1 and len(rows.get('repositories',[]))==1,
                    'EXCESSIVE_SETUP_INSTALLATION_SCOPE')
            check_repository(rows['repositories'][0])
        finally:self._revoke(credential);del credential

    def principal(self):
        self.discover();self._scope_audit()
        return {'kind':'setup_installation','app_id':APP_ID,'app_owner_id':APP_OWNER_ID,
            'installation_id':self.installation_id,'account_id':OWNER_ID,
            'repository_id':REPOSITORY_ID,'repository':REPOSITORY,
            'repository_selection':'selected','full_grant_repository_ids':[REPOSITORY_ID],
            'permissions':dict(self.installation_permissions),
            'registered_permissions':dict(self.registered_permissions),'suspended_at':None}

    def operation_status(self, operation):
        """Live, scope-audited permission observation; never authorizes execution."""
        required=required_permissions(operation);principal=self.principal()
        allowed=permits(principal['permissions'],required)
        return {'operation':operation,'registered_permissions':dict(self.registered_permissions),
            'installation_permissions':dict(self.installation_permissions),
            'required_permissions':required,'token_permissions_if_authorized':required,
            'requested_token_permissions':dict(self._credential_permissions) if self._credential_permissions else None,
            'permission_status':'GRANTED' if allowed else 'NOT_GRANTED',
            'contents_upgrade':'PENDING_OWNER_APPROVAL' if self.registered_permissions['contents']=='write'
                and self.installation_permissions['contents']=='read' else 'NO_PENDING_CONTENTS_UPGRADE',
            'execution_authorization':'NOT_GRANTED_BY_OBSERVATION'}

    def credential(self, operation='inspect', *, authorization=None):
        require(not self._closed,'SETUP_SESSION_CLOSED')
        permissions=required_permissions(operation)
        if operation=='branch_cutover':
            require(authorization==CUTOVER_CONFIRMATION,'EXPLICIT_BRANCH_CUTOVER_AUTHORIZATION_REQUIRED')
            try:
                self.principal()
                require(permits(self.installation_permissions,permissions),
                        'SETUP_OPERATION_PERMISSION_NOT_GRANTED: '+operation)
            except AuthError:
                self.close_credentials()
                raise
        if self._credential and self._credential_operation==operation and self.clock()+60<self._expires:
            return self._credential
        if self._credential:
            self.close_credentials()
        if operation!='branch_cutover':self.principal()
        require(permits(self.installation_permissions,permissions),
                'SETUP_OPERATION_PERMISSION_NOT_GRANTED: '+operation)
        raw=self._app('POST','/app/installations/'+str(self.installation_id)+'/access_tokens',
            {'repository_ids':[REPOSITORY_ID],'permissions':permissions})
        credential=raw.get('token')
        require(isinstance(credential,str) and credential,'SETUP_CREDENTIAL_MISSING')
        try:
            require(raw.get('permissions')==permissions,'SETUP_CREDENTIAL_PERMISSION_MISMATCH')
            require(len(raw.get('repositories',[]))==1,'EXCESSIVE_SETUP_CREDENTIAL_SCOPE')
            check_repository(raw['repositories'][0])
            expires=dt.datetime.fromisoformat(raw['expires_at'].replace('Z','+00:00')).timestamp()
            require(self.clock()+60<expires<=self.clock()+3660,'INVALID_SETUP_CREDENTIAL_EXPIRY')
        except Exception:
            self._revoke(credential)
            raise AuthError('SETUP_CREDENTIAL_REJECTED') from None
        self._credential=credential;self._expires=expires
        self._credential_operation=operation;self._credential_permissions=dict(permissions)
        return self._credential

    def uninstall(self, expected_id, confirmation):
        exact=f'UNINSTALL SETUP APP {APP_ID} INSTALLATION {expected_id} FROM {REPOSITORY}'
        require(type(expected_id) is int and expected_id>0 and confirmation==exact,
                'EXPLICIT_EXACT_SETUP_UNINSTALL_CONFIRMATION_REQUIRED')
        require(self.installation_id in (None,expected_id),'SETUP_INSTALLATION_ID_MISMATCH')
        self.installation_id=expected_id
        self.principal()  # Live identity and full grant before the sole deletion.
        self.close_credentials()
        self._app('DELETE','/app/installations/'+str(expected_id))
        for path in ('/app/installations/'+str(expected_id),'/repos/'+REPOSITORY+'/installation'):
            try:self._app('GET',path)
            except AuthHttpError as error:
                require(error.status==404,'SETUP_UNINSTALL_VERIFICATION_FAILED')
            else:raise AuthError('SETUP_INSTALLATION_STILL_AVAILABLE')
        return {'status':'PASS','setup_app_id':APP_ID,'installation_id':expected_id,
                'repository':REPOSITORY,'installation_removed':True,
                'repository_resources_modified':False,'permanent_writer_modified':False}

    def close_credentials(self):
        credential=self._credential;self._credential=None;self._expires=0
        self._credential_operation=None;self._credential_permissions=None
        if credential:
            try:self._revoke(credential)
            finally:del credential

    def close(self):
        try:self.close_credentials()
        finally:self._closed=True;self.signer.close()

    def __repr__(self):return '<SetupSession credentials=redacted>'
