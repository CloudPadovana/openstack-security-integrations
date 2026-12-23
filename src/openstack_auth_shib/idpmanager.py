#  Copyright (c) 2014 INFN - "Istituto Nazionale di Fisica Nucleare" - Italy
#  All Rights Reserved.
#
#  Licensed under the Apache License, Version 2.0 (the "License"); you may
#  not use this file except in compliance with the License. You may obtain
#  a copy of the License at
#
#  http://www.apache.org/licenses/LICENSE-2.0
#
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#  WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#  License for the specific language governing permissions and limitations
#  under the License. 

import logging
from urllib.parse import urlencode

from django.conf import settings

from openstack_dashboard.api import keystone as keystone_api
from keystone.federation import utils as federation_utils


LOG = logging.getLogger(__name__)

class Federated_Account:

    idp_equiv = getattr(settings, 'IDP_EQUIV', {
        'studenti.unipd.it' : 'unipd.it'
    })

    def __init__(self, request):

        self.root_url = request.META['SCRIPT_NAME']
        self.username = None
        self.idpid = None
        self.provider = 'Unknown'
        self.email = None
        self.givenname = None
        self.sn = None

        for idp_item in ['Shib-Identity-Provider', 'OIDC-iss', 'OIDC_CLAIM_iss']:
            if idp_item in request.META:
                self.idpid = request.META[idp_item]
                break

        for prov_item in ['OIDC-organisation_name', 'OIDC_CLAIM_organisation_name']:
            if prov_item in request.META:
                self.provider = request.META[idp_item]
                break

        for usr_item in ['OIDC-preferred_username', 'OIDC_CLAIM_preferred_username']:
            if usr_item in request.META:
                self.username = request.META[usr_item]
                break

        if 'Shib-Identity-Provider' in request.META:
            self.username = request.META['REMOTE_USER']
            idx = request.META['REMOTE_USER'].find('@')
            tmp_prov = request.META['REMOTE_USER'][idx+1:] if idx > 0 else 'Unknown'
            self.provider = Federated_Account.idp_equiv.get(tmp_prov, tmp_prov)

        # TODO get rid of it
        if self.idpid and getattr(settings, 'ENABLE_RULES', False) and not self.username:
            entity_table = getattr(settings, 'WEBSSO_IDP_ENTITIES', {})
            mapping_table = getattr(settings, 'WEBSSO_IDP_MAPPING', {})
            rule_table = getattr(settings, 'WEBSSO_IDP_RULES', {})

            step1 = list(x for x in Federated_Account.entity_table.items()
                         if self.idpid in x[1])
            if len(step1) > 0:
                step2 = list(x for x in Federated_Account.mapping_table.items()
                             if step1[0][0] == x[1][0])
                if len(step2) > 0:
                    rules = Federated_Account.rule_table.get(step2[0][0], [])

                    try:
                        ruleproc = federation_utils.RuleProcessor(step2[0][0], rules)
                        res = ruleproc.process(request.META)
                        if res and 'user' in res:
                            self.username = res['user']['name']
                            LOG.debug("Found account: %s" % self.username)
                        else:
                            LOG.debug("No rule for %s" % step2[0][0])
                    except Exception as exc:
                        LOG.debug(str(exc), exc_info=True)
                else:
                    LOG.debug("No mapping for %s" % step1[0][0])
            else:
                LOG.debug("No identity provider for %s" % self.idpid)

        for m_item in ['mail', 'OIDC-email', 'OIDC_CLAIM_email']:
            if m_item in request.META:
                self.email = request.META[m_item].split(';')[0]
                break

        for gn_item in ['givenName', 'OIDC-given_name', 'OIDC_CLAIM_given_name']:
            if gn_item in request.META:
                self.givenname = request.META[gn_item]
                break

        for sn_item in ['sn', 'OIDC-family_name', 'OIDC_CLAIM_family_name']:
            if sn_item in request.META:
                self.sn = request.META[sn_item]
                break

    def __bool__(self):
        return self.username != None

def get_logout_url(request, *args):

    tmpu = 'https://%s:%s' % (
        request.META['SERVER_NAME'],
        request.META['SERVER_PORT']
    )
    tmpu += args[0] if len(args) else '/dashboard'

    if 'Shib-Identity-Provider' in request.META:
        return '/Shibboleth.sso/Logout?%s' % urlencode({ 'return' : tmpu })

    for idp_item in ['OIDC-iss', 'OIDC_CLAIM_iss']:
        if idp_item in request.META:
            redir_path = getattr(settings, 'OIDC_REDIRECT_PATH', 
                                 request.META['SCRIPT_NAME'] + '/redirect-uri')
            return '%s?%s' % (redir_path, urlencode({ 'logout' : tmpu }))

    return None

def postproc_logout(request, response):
    # for any further customizations
    return response



