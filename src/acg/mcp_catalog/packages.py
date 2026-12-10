"""Describe package launch requirements without installing or starting anything."""
from .common import canonical


def readiness(package):
    variables=package.get('environmentVariables') or []
    required=[];secrets=[]
    for item in variables:
        if not isinstance(item,dict):continue
        if item.get('isRequired'):required.append(item.get('name'))
        if item.get('isSecret'):secrets.append(item.get('name'))
    kind=package.get('registryType')
    runtime=package.get('runtimeHint') or {'npm':'Node.js package runner','pypi':'Python package runner','oci':'OCI-compatible runtime','cargo':'Rust package build/runner','nuget':'.NET package runner','mcpb':'MCP bundle-compatible host'}.get(kind,'unknown')
    return dict(runtime_description=runtime,declared_version=package.get('version'),
                version_declared=bool(package.get('version')),
                required_environment_names_json=canonical(required),secret_environment_names_json=canonical(secrets),
                environment_declarations_json=canonical(variables),runtime_arguments_json=canonical(package.get('runtimeArguments',[])),
                package_arguments_json=canonical(package.get('packageArguments',[])),
                execution_status='not_attempted',reason='No third-party package execution authorized; runtime and configuration require review')
