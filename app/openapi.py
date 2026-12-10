from flask import jsonify, render_template_string


OPENAPI_SPEC = {
    'openapi': '3.0.3',
    'info': {
        'title': 'Health Information System API',
        'description': 'Multi-tenant REST API for organizations, clients, programs, care workflows, reporting, integrations, and billing.',
        'version': '1.0.0',
    },
    'servers': [{'url': '/'}],
    'components': {
        'securitySchemes': {
            'bearerAuth': {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'},
            'apiKeyAuth': {'type': 'apiKey', 'in': 'header', 'name': 'X-API-Key',
                           'description': 'Integration credential; organization is taken from the key.'},
        },
        'parameters': {
            'OrganizationHeader': {
                'name': 'X-Organization-ID',
                'in': 'header',
                'required': True,
                'schema': {'type': 'string', 'format': 'uuid'},
                'description': 'Active organization ID',
            }
        },
        'schemas': {
            'Error': {
                'type': 'object',
                'properties': {'error': {'type': 'string'}, 'errors': {'type': 'object'}},
            }
        },
    },
    'security': [{'bearerAuth': []}],
    'tags': [
        {'name': 'Health'}, {'name': 'Authentication'}, {'name': 'Organizations'},
        {'name': 'Clients'}, {'name': 'Programs'}, {'name': 'Care Work'},
        {'name': 'Service Delivery'}, {'name': 'Reports'}, {'name': 'Integrations'},
        {'name': 'Billing'},
    ],
    'paths': {
        '/': {'get': {'tags': ['Health'], 'security': [], 'summary': 'API landing response', 'responses': {'200': {'description': 'API is running'}}}},
        '/health/live': {'get': {'tags': ['Health'], 'security': [], 'summary': 'Liveness check', 'responses': {'200': {'description': 'Process is alive'}}}},
        '/health/ready': {'get': {'tags': ['Health'], 'security': [], 'summary': 'Database readiness check', 'responses': {'200': {'description': 'Database is ready'}, '503': {'description': 'Database is unavailable'}}}},
        '/auth/register': {'post': {'tags': ['Authentication'], 'security': [], 'summary': 'Register a user', 'responses': {'201': {'description': 'User created'}, '400': {'description': 'Invalid input'}, '409': {'description': 'User already exists'}}}},
        '/auth/login': {'post': {'tags': ['Authentication'], 'security': [], 'summary': 'Log in and receive a JWT', 'responses': {'200': {'description': 'Access token returned'}, '401': {'description': 'Invalid credentials'}}}},
        '/organizations': {
            'get': {'tags': ['Organizations'], 'summary': 'List organizations', 'responses': {'200': {'description': 'Organizations returned'}}},
            'post': {'tags': ['Organizations'], 'summary': 'Create an organization', 'responses': {'201': {'description': 'Organization created'}, '400': {'description': 'Invalid input'}}},
        },
        '/organizations/{organization_id}': {'get': {'tags': ['Organizations'], 'summary': 'Get organization details', 'parameters': [{'name': 'organization_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Organization returned'}, '404': {'description': 'Organization not found'}}}},
        '/organizations/{organization_id}/invitations': {'post': {'tags': ['Organizations'], 'summary': 'Invite an organization member', 'parameters': [{'name': 'organization_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Invitation created'}, '409': {'description': 'Invitation conflict'}}}},
        '/organizations/invitations/accept': {'post': {'tags': ['Organizations'], 'summary': 'Accept an organization invitation', 'responses': {'200': {'description': 'Membership activated'}, '400': {'description': 'Invalid invitation'}}}},
        '/clients': {
            'get': {'tags': ['Clients'], 'summary': 'Search clients', 'parameters': [{'name': 'name', 'in': 'query', 'required': True, 'schema': {'type': 'string'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Matching clients returned'}, '400': {'description': 'Missing name query'}}},
            'post': {'tags': ['Clients'], 'summary': 'Register a client', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Client created'}, '409': {'description': 'Possible duplicate'}}},
        },
        '/clients/{client_id}': {'get': {'tags': ['Clients'], 'summary': 'Get client profile', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Client returned'}, '404': {'description': 'Client not found'}}}},
        '/clients/{client_id}/consents': {'post': {'tags': ['Clients'], 'summary': 'Record client consent', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Consent recorded'}}}},
        '/clients/{client_id}/documents': {'post': {'tags': ['Clients'], 'summary': 'Record a client document', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Document recorded'}}}},
        '/clients/{client_id}/timeline': {'get': {'tags': ['Clients'], 'summary': 'Get client timeline', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Timeline returned'}, '404': {'description': 'Client not found'}}}},
        '/clients/{client_id}/enroll': {'post': {'tags': ['Clients'], 'summary': 'Enroll a client in programs', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Enrollment result returned'}, '404': {'description': 'Client not found'}}}},
        '/clients/{client_id}/enrollments/{program_id}': {'patch': {'tags': ['Clients'], 'summary': 'Update enrollment status', 'parameters': [{'name': 'client_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'name': 'program_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Enrollment updated'}, '404': {'description': 'Enrollment not found'}}}},
        '/programs': {
            'get': {'tags': ['Programs'], 'summary': 'List programs', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Programs returned'}}},
            'post': {'tags': ['Programs'], 'summary': 'Create a program', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Program created'}, '409': {'description': 'Program already exists'}}},
        },
        '/programs/{program_id}': {'get': {'tags': ['Programs'], 'summary': 'Get program details', 'parameters': [{'name': 'program_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Program returned'}}}, 'patch': {'tags': ['Programs'], 'summary': 'Update program lifecycle', 'parameters': [{'name': 'program_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Program updated'}}}},
        '/appointments': {'get': {'tags': ['Care Work'], 'summary': 'List appointments', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Appointments returned'}}}, 'post': {'tags': ['Care Work'], 'summary': 'Create an appointment', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Appointment created'}}}},
        '/follow-ups': {'get': {'tags': ['Care Work'], 'summary': 'List follow-ups', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Follow-ups returned'}}}, 'post': {'tags': ['Care Work'], 'summary': 'Create a follow-up', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Follow-up created'}}}},
        '/referrals': {'get': {'tags': ['Care Work'], 'summary': 'List referrals', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Referrals returned'}}}, 'post': {'tags': ['Care Work'], 'summary': 'Create a referral', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Referral created'}}}},
        '/assessment-templates': {'get': {'tags': ['Service Delivery'], 'summary': 'List assessment templates', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Templates returned'}}}, 'post': {'tags': ['Service Delivery'], 'summary': 'Create an assessment template', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Template created'}}}},
        '/service-deliveries': {'get': {'tags': ['Service Delivery'], 'summary': 'List service deliveries', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Deliveries returned'}}}, 'post': {'tags': ['Service Delivery'], 'summary': 'Record a service delivery', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Delivery created'}}}},
        '/reports/dashboard': {'get': {'tags': ['Reports'], 'summary': 'Get dashboard metrics', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Dashboard metrics returned'}}}},
        '/reports/programs': {'get': {'tags': ['Reports'], 'summary': 'Get program reporting', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Program report returned'}}}},
        '/reports/exports': {'post': {'tags': ['Reports'], 'summary': 'Create a report export', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'CSV export created'}}}},
        '/integrations/imports/clients/preview': {'post': {'tags': ['Integrations'], 'security': [{'bearerAuth': []}, {'apiKeyAuth': []}], 'summary': 'Preview a client import', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Import preview returned'}}}},
        '/integrations/imports/clients/commit': {'post': {'tags': ['Integrations'], 'security': [{'bearerAuth': []}, {'apiKeyAuth': []}], 'summary': 'Commit an idempotent client import', 'parameters': [{'name': 'Idempotency-Key', 'in': 'header', 'required': True, 'schema': {'type': 'string', 'maxLength': 255}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Import committed'}, '409': {'description': 'Idempotency or import conflict'}}}},
        '/integrations/credentials': {'get': {'tags': ['Integrations'], 'summary': 'List integration credentials', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Credentials returned'}}}, 'post': {'tags': ['Integrations'], 'summary': 'Create an integration credential', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Credential created'}}}},
        '/integrations/webhooks': {'get': {'tags': ['Integrations'], 'summary': 'List webhooks', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Webhooks returned'}}}, 'post': {'tags': ['Integrations'], 'summary': 'Create a webhook', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Webhook created'}}}},
        '/integrations/webhooks/{endpoint_id}/rotate-secret': {'post': {'tags': ['Integrations'], 'summary': 'Rotate a webhook signing secret', 'parameters': [{'name': 'endpoint_id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}}, {'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'New signing secret returned once'}, '404': {'description': 'Webhook endpoint not found'}}}},
        '/billing/plans': {'get': {'tags': ['Billing'], 'summary': 'List billing plans', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Plans returned'}}}},
        '/billing/checkout': {'post': {'tags': ['Billing'], 'summary': 'Start a Paystack checkout for a paid plan (channel: card or mpesa)', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'201': {'description': 'Paystack authorization_url returned'}, '400': {'description': 'Plan not payable with this channel or currency'}, '409': {'description': 'Card subscription already active'}, '502': {'description': 'Payment provider error'}, '503': {'description': 'Payment provider not configured'}}}},
        '/billing/paystack/webhook': {'post': {'tags': ['Billing'], 'security': [], 'summary': 'Paystack webhook (verified by X-Paystack-Signature)', 'responses': {'200': {'description': 'Event processed'}, '401': {'description': 'Invalid signature'}, '503': {'description': 'Retry later'}}}},
        '/billing/subscription/change-plan': {'post': {'tags': ['Billing'], 'summary': 'Switch to a free plan (paid plans use checkout)', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Plan changed'}, '402': {'description': 'Paid plan requires operator activation'}, '403': {'description': 'Subscription suspended'}}}},
        '/billing/subscription/lifecycle': {'post': {'tags': ['Billing'], 'summary': 'Cancel, or restore a cancelled, subscription', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Subscription updated'}, '409': {'description': 'Only cancelled subscriptions can be restored'}}}},
        '/billing/subscription': {'get': {'tags': ['Billing'], 'summary': 'Get active subscription', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Subscription returned'}, '404': {'description': 'Subscription not found'}}}},
        '/billing/entitlements': {'get': {'tags': ['Billing'], 'summary': 'Get subscription entitlements', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Entitlements returned'}, '402': {'description': 'Subscription required'}}}},
        '/billing/invoices': {'get': {'tags': ['Billing'], 'summary': 'List invoices', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Invoices returned'}}}},
        '/billing/usage': {'get': {'tags': ['Billing'], 'summary': 'Get usage records', 'parameters': [{'$ref': '#/components/parameters/OrganizationHeader'}], 'responses': {'200': {'description': 'Usage returned'}}}},
    },
}


SWAGGER_HTML = '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Health Information System API</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({url: '/openapi.json', dom_id: '#swagger-ui', deepLinking: true});
  </script>
</body>
</html>'''


def register_openapi_routes(app):
    @app.get('/openapi.json')
    def openapi_json():
        return jsonify(OPENAPI_SPEC)

    @app.get('/docs')
    def api_docs():
        return render_template_string(SWAGGER_HTML)
