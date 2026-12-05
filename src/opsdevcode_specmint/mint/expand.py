"""Compile-time blueprint expansion. Offline; no evaluation, loops, or fetch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from opsdevcode_specmint.mint.ast import (
    BlueprintDecl,
    BlueprintInput,
    InstanceBinding,
    InstanceDecl,
    MintModule,
    MintProgram,
    SourceSpan,
    TargetDecl,
)
from opsdevcode_specmint.mint.errors import coded_error

EXPANSION_SCHEMA = "mint.expansion/v0"
_INPUT_TYPES = frozenset({"string", "int", "bool"})


@dataclass(frozen=True, slots=True)
class ExpansionValue:
    name: str
    type_name: str
    value: Any
    source: str
    defined: SourceSpan
    bound: SourceSpan | None


@dataclass(frozen=True, slots=True)
class ExpansionInstance:
    instance_id: str
    blueprint_name: str
    blueprint_fqid: str
    blueprint_span: SourceSpan
    instance_span: SourceSpan
    target: TargetDecl
    capabilities: tuple[tuple[str, str], ...]
    values: tuple[ExpansionValue, ...]


@dataclass(frozen=True, slots=True)
class Expansion:
    blueprint_name: str = ""
    blueprint_fqid: str = ""
    blueprint_span: SourceSpan | None = None
    instances: tuple[ExpansionInstance, ...] = ()

    def to_canonical_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "instances": [_instance_payload(item) for item in self.instances],
            "ok": True,
            "schema": EXPANSION_SCHEMA,
        }
        if self.blueprint_fqid:
            payload["blueprint"] = {
                "fqid": self.blueprint_fqid,
                "name": self.blueprint_name,
                "source": _location(self.blueprint_span),
            }
        return payload


def expand_blueprints(
    modules: tuple[MintModule, ...], *, root_unit: str
) -> tuple[tuple[MintModule, ...], Expansion]:
    by_ns = _namespaces(modules)
    by_unit = {item.unit_id: item for item in modules}
    root = by_unit.get(root_unit)
    if root is None:
        return modules, Expansion()
    _reject_non_root_instances(modules, root_unit=root_unit)
    if not root.instances:
        if any(module.blueprints for module in modules):
            return modules, Expansion()
        return modules, Expansion()
    catalog = _blueprint_catalog(modules)
    expanded_root, expansion = _expand_root(root, by_ns=by_ns, catalog=catalog)
    rewritten = tuple(expanded_root if item.unit_id == root_unit else item for item in modules)
    return rewritten, expansion


def _namespaces(modules: tuple[MintModule, ...]) -> dict[str, MintModule]:
    by_ns: dict[str, MintModule] = {}
    for module in modules:
        if module.namespace in by_ns:
            other = by_ns[module.namespace]
            raise coded_error(
                "MINT_DUPLICATE_NAMESPACE",
                f"namespace {module.namespace} is declared more than once; "
                "keep one compilation unit per namespace",
                span=module.span,
                related=(other.span,),
            )
        by_ns[module.namespace] = module
    return by_ns


def _reject_non_root_instances(modules: tuple[MintModule, ...], *, root_unit: str) -> None:
    for module in modules:
        if module.unit_id == root_unit or not module.instances:
            continue
        raise coded_error(
            "MINT_BLUEPRINT",
            "instantiate blueprints only in the root unit; "
            "do not silently collect instances from other files",
            span=module.instances[0].span,
        )


def _blueprint_catalog(
    modules: tuple[MintModule, ...],
) -> dict[tuple[str, str], tuple[MintModule, BlueprintDecl]]:
    catalog: dict[tuple[str, str], tuple[MintModule, BlueprintDecl]] = {}
    for module in modules:
        for blueprint in module.blueprints:
            key = (module.namespace, blueprint.name)
            if key in catalog:
                other = catalog[key][1]
                raise coded_error(
                    "MINT_DUPLICATE_DECLARATION",
                    f"duplicate declaration {module.namespace}/blueprint/{blueprint.name}; "
                    f"keep one {blueprint.name} in {module.namespace}",
                    span=blueprint.span,
                    related=(other.span,),
                )
            catalog[key] = (module, blueprint)
    return catalog


def _expand_root(
    root: MintModule,
    *,
    by_ns: dict[str, MintModule],
    catalog: dict[tuple[str, str], tuple[MintModule, BlueprintDecl]],
) -> tuple[MintModule, Expansion]:
    seen_instances: dict[str, SourceSpan] = {}
    resolved: list[tuple[InstanceDecl, MintModule, BlueprintDecl]] = []
    for instance in root.instances:
        if instance.name in seen_instances:
            raise coded_error(
                "MINT_DUPLICATE_DECLARATION",
                f"duplicate instance {instance.name}; keep one instance id per root",
                span=instance.span,
                related=(seen_instances[instance.name],),
            )
        seen_instances[instance.name] = instance.span
        owner, blueprint = _resolve_blueprint(instance, root=root, by_ns=by_ns, catalog=catalog)
        resolved.append((instance, owner, blueprint))
    blueprint_names = {item[2].name for item in resolved}
    if len(blueprint_names) > 1:
        raise coded_error(
            "MINT_BLUEPRINT",
            "instantiate one blueprint per program in v0; mixing blueprints would infer policy",
            span=root.instances[0].span,
        )
    if root.automations:
        raise coded_error(
            "MINT_BLUEPRINT",
            "do not mix explicit automations with blueprint instances; "
            "the blueprint already declares policy",
            span=root.automations[0].span,
        )
    existing_targets = {item.name: item.span for item in root.targets}
    rows: list[ExpansionInstance] = []
    targets: list[TargetDecl] = list(root.targets)
    for instance, owner, blueprint in resolved:
        if instance.name in existing_targets:
            raise coded_error(
                "MINT_DUPLICATE_DECLARATION",
                f"duplicate declaration {root.namespace}/target/{instance.name}; "
                "instance ids must not collide with declared targets",
                span=instance.span,
                related=(existing_targets[instance.name],),
            )
        target, values = _instantiate(instance, blueprint=blueprint, namespace=root.namespace)
        existing_targets[instance.name] = instance.span
        targets.append(target)
        rows.append(
            ExpansionInstance(
                instance_id=instance.name,
                blueprint_name=blueprint.name,
                blueprint_fqid=f"{owner.namespace}/blueprint/{blueprint.name}",
                blueprint_span=blueprint.span,
                instance_span=instance.span,
                target=target,
                capabilities=_capabilities(blueprint.automation),
                values=values,
            )
        )
    template = resolved[0][2].automation
    automation = MintProgram(
        edition=template.edition,
        automation_id=template.automation_id,
        owner=template.owner,
        intent=template.intent,
        automation_type=template.automation_type,
        automation_version=template.automation_version,
        sandbox=template.sandbox,
        evidence=template.evidence,
        status=template.status,
        span=template.span,
        apply_targets=tuple(instance.name for instance, _, _ in resolved),
        extra_capabilities=template.extra_capabilities,
    )
    _reject_unsupported_route(automation, targets, span=template.span)
    expanded = MintModule(
        edition=root.edition,
        unit_id=root.unit_id,
        namespace=root.namespace,
        imports=root.imports,
        consts=root.consts,
        types=root.types,
        targets=tuple(targets),
        extensions=root.extensions,
        automations=(automation,),
        classic=False,
        span=root.span,
        blueprints=root.blueprints,
        instances=(),
    )
    first = rows[0]
    return expanded, Expansion(
        blueprint_name=first.blueprint_name,
        blueprint_fqid=first.blueprint_fqid,
        blueprint_span=first.blueprint_span,
        instances=tuple(rows),
    )


def _resolve_blueprint(
    instance: InstanceDecl,
    *,
    root: MintModule,
    by_ns: dict[str, MintModule],
    catalog: dict[tuple[str, str], tuple[MintModule, BlueprintDecl]],
) -> tuple[MintModule, BlueprintDecl]:
    raw = instance.blueprint
    local = catalog.get((root.namespace, raw))
    if local is not None and "." not in raw:
        return local
    alias, _, name = raw.rpartition(".")
    if alias:
        imported_ns = _imported_namespace(root, alias, span=instance.span)
        found = catalog.get((imported_ns, name))
        if found is None:
            raise coded_error(
                "MINT_UNKNOWN_SYMBOL",
                f"unknown blueprint {raw}; import it or declare it in {root.namespace}",
                span=instance.span,
            )
        return found
    matches = [item for key, item in catalog.items() if key[1] == raw]
    imported = [
        item
        for item in matches
        if item[0].namespace in {imp.namespace for imp in root.imports}
        or item[0].namespace == root.namespace
    ]
    unique = imported if imported else matches
    if len(unique) > 1:
        first, second = unique[0][1], unique[1][1]
        raise coded_error(
            "MINT_AMBIGUOUS_SYMBOL",
            f"ambiguous blueprint {raw}; qualify the reference",
            span=instance.span,
            related=(first.span, second.span),
        )
    if len(unique) == 1:
        owner, blueprint = unique[0]
        if owner.namespace != root.namespace and owner.namespace not in {
            item.namespace for item in root.imports
        }:
            raise coded_error(
                "MINT_UNKNOWN_SYMBOL",
                f"unknown blueprint {raw}; import it or declare it in {root.namespace}",
                span=instance.span,
            )
        return unique[0]
    raise coded_error(
        "MINT_UNKNOWN_SYMBOL",
        f"unknown blueprint {raw}; import it or declare it in {root.namespace}",
        span=instance.span,
    )


def _imported_namespace(root: MintModule, alias: str, *, span: SourceSpan) -> str:
    for item in root.imports:
        name = item.alias or item.namespace
        if name == alias or item.namespace == alias:
            return item.namespace
    raise coded_error(
        "MINT_INVALID_QUALIFIED_REF",
        f"invalid qualified reference {alias}; import the namespace and use alias.name",
        span=span,
    )


def _instantiate(
    instance: InstanceDecl,
    *,
    blueprint: BlueprintDecl,
    namespace: str,
) -> tuple[TargetDecl, tuple[ExpansionValue, ...]]:
    by_name = {item.name: item for item in blueprint.inputs}
    bound: dict[str, InstanceBinding] = {item.name: item for item in instance.bindings}
    for name in bound:
        spec = by_name.get(name)
        if spec is None:
            raise coded_error(
                "MINT_BLUEPRINT",
                f"unknown input {name} on instance {instance.name}; "
                f"blueprint {blueprint.name} does not declare it",
                span=bound[name].span,
                related=(blueprint.span,),
            )
        if spec.fixed:
            raise coded_error(
                "MINT_BLUEPRINT",
                f"refuse override of fixed policy {name} on instance {instance.name}",
                span=bound[name].span,
                related=(spec.span,),
            )
    env: dict[str, Any] = {}
    values: list[ExpansionValue] = []
    for spec in blueprint.inputs:
        binding = bound.get(spec.name)
        if binding is not None:
            _assert_type(spec, binding.value, span=binding.span)
            env[spec.name] = binding.value
            values.append(
                ExpansionValue(
                    name=spec.name,
                    type_name=spec.type_name,
                    value=binding.value,
                    source="instance",
                    defined=spec.span,
                    bound=binding.span,
                )
            )
            continue
        if spec.fixed or spec.has_default:
            _assert_type(spec, spec.default, span=spec.span)
            env[spec.name] = spec.default
            values.append(
                ExpansionValue(
                    name=spec.name,
                    type_name=spec.type_name,
                    value=spec.default,
                    source="fixed" if spec.fixed else "default",
                    defined=spec.span,
                    bound=None,
                )
            )
            continue
        raise coded_error(
            "MINT_BLUEPRINT",
            f"missing input {spec.name} on instance {instance.name}; "
            f"set {spec.name} {spec.type_name}",
            span=instance.span,
            related=(spec.span,),
        )
    config = tuple(
        (key, _substitute(value, env, span=blueprint.target.span, blueprint=blueprint))
        for key, value in blueprint.target.config
    )
    target = TargetDecl(
        name=instance.name,
        kind=blueprint.target.kind,
        config=config,
        span=instance.span,
    )
    apply_names = set(blueprint.automation.apply_targets)
    if apply_names and apply_names != {blueprint.target.name}:
        raise coded_error(
            "MINT_BLUEPRINT",
            f"blueprint {blueprint.name} must apply its declared target {blueprint.target.name}",
            span=blueprint.automation.span,
        )
    _ = namespace
    return target, tuple(values)


def _substitute(
    value: Any,
    env: dict[str, Any],
    *,
    span: SourceSpan,
    blueprint: BlueprintDecl,
) -> Any:
    if isinstance(value, tuple) and len(value) == 2 and value[0] == "ref":
        name = str(value[1])
        if name not in env:
            raise coded_error(
                "MINT_BLUEPRINT",
                f"unknown blueprint reference {name}; use an input or fixed name",
                span=span,
                related=(blueprint.span,),
            )
        return env[name]
    if isinstance(value, dict):
        return {
            key: _substitute(inner, env, span=span, blueprint=blueprint)
            for key, inner in value.items()
        }
    return value


def _assert_type(spec: BlueprintInput, value: Any, *, span: SourceSpan) -> None:
    got = _literal_type(value)
    if spec.type_name not in _INPUT_TYPES:
        raise coded_error(
            "MINT_TYPE_MISMATCH",
            f"blueprint input {spec.name} type {spec.type_name} is not string, int, or bool",
            span=spec.span,
        )
    if got != spec.type_name:
        raise coded_error(
            "MINT_TYPE_MISMATCH",
            f"blueprint input {spec.name} wants {spec.type_name}, got {got}",
            span=span,
            related=(spec.span,),
        )


def _literal_type(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, str):
        return "string"
    return "unknown"


def _capabilities(program: MintProgram) -> tuple[tuple[str, str], ...]:
    items: list[tuple[str, str]] = []
    if program.automation_type:
        items.append((program.automation_type, program.automation_version))
    items.extend(program.extra_capabilities)
    return tuple(sorted(set(items)))


def _reject_unsupported_route(
    automation: MintProgram, targets: list[TargetDecl], *, span: SourceSpan
) -> None:
    from opsdevcode_specmint.mint.catalog import capability_for

    needed = _capabilities(automation)
    kinds = {item.kind for item in targets}
    for cap_type, version in needed:
        decl = capability_for(cap_type, version)
        if decl is None:
            continue
        if kinds and not kinds & decl.target_kinds:
            raise coded_error(
                "MINT_UNSUPPORTED_CAPABILITY",
                f"capability {cap_type} is incompatible with targets {sorted(kinds)}; "
                f"accepted kinds are {sorted(decl.target_kinds)}",
                span=span,
            )


def _instance_payload(item: ExpansionInstance) -> dict[str, Any]:
    config = {key: value for key, value in item.target.config}
    return {
        "blueprint": {
            "fqid": item.blueprint_fqid,
            "name": item.blueprint_name,
            "source": _location(item.blueprint_span),
        },
        "capabilities": [
            {"type": cap_type, "version": version} for cap_type, version in item.capabilities
        ],
        "id": item.instance_id,
        "source": _location(item.instance_span),
        "target": {
            "config": config,
            "id": item.target.name,
            "kind": item.target.kind,
        },
        "values": [_value_payload(value) for value in item.values],
    }


def _value_payload(item: ExpansionValue) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "defined": _location(item.defined),
        "name": item.name,
        "source": item.source,
        "type": item.type_name,
        "value": item.value,
    }
    if item.bound is not None:
        payload["bound"] = _location(item.bound)
    return payload


def _location(span: SourceSpan | None) -> dict[str, Any] | None:
    if span is None:
        return None
    return {"column": span.column, "line": span.line, "unit": span.unit}
