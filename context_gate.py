#!/usr/bin/env python3
"""An optional context-declaration gate for Denominator Ledger.

Declares rather than authenticates opportunity definitions, eligibility/completion
rule identifiers and exact reporting windows. No causal or statistical inference.
"""
from __future__ import annotations
import argparse, csv, io, json, hashlib, re, sys
from datetime import date
from pathlib import Path
from audit import FIELDS
from compare import compare

GROUP_FIELDS=("opportunity_definition_id","eligibility_rule_id","completion_rule_id",
              "window_start","window_end_exclusive")
TOP_FIELDS={"version","ledger_sha256","groups"}
ID_RE=re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,95}\Z")
SHA_RE=re.compile(r"[0-9a-f]{64}\Z")
DATE_RE=re.compile(r"\d{4}-\d{2}-\d{2}\Z")
RULE_CARD="comparability-review"
SCOPE=("Checks declared identifier and date equality, plus metadata binding to the exact ledger bytes. "
       "Matching declarations do not prove truthful source definitions, actual data comparability, "
       "underlying equal completion, a quality ranking, or causality. Unknown documentation or eligibility "
       "remains subject to separate descriptive bounds and human review. This report is not a Knolo receipt.")

def strict_json(text):
    def pairs(p):
        result={}
        for k,v in p:
            if k in result:
                raise ValueError(f"duplicate JSON key: {k}")
            result[k]=v
        return result
    def bad_constant(x):
        raise ValueError(f"invalid JSON constant: {x}")
    return json.loads(text,object_pairs_hook=pairs,parse_constant=bad_constant)

def iso_date(value, group, field):
    if not isinstance(value,str) or not DATE_RE.fullmatch(value):
        raise ValueError(f"{group}: {field} must be ISO YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as e:
        raise ValueError(f"{group}: invalid {field}") from e

def read_rows(raw):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""),strict=True)
    if tuple(reader.fieldnames or ())!=FIELDS:
        raise ValueError("expected CSV header: "+",".join(FIELDS))
    return list(reader)

def base_report(left,right,digest,status,reasons):
    return {"version":1,"left":left,"right":right,"ledger_sha256":digest,
            "status":status,"blocked_reasons":reasons,"declaration_differences":[],
            "comparison":None,"rule_card":RULE_CARD,"scope":SCOPE}

def evaluate(ledger_bytes,context,left,right):
    if not isinstance(left,str) or not isinstance(right,str) or left==right or not left or not right:
        raise ValueError("choose distinct nonempty group labels")
    digest=hashlib.sha256(ledger_bytes).hexdigest()
    if not isinstance(context,dict) or set(context)!=TOP_FIELDS:
        raise ValueError("context requires version, ledger_sha256 and groups only")
    if type(context["version"]) is not int or context["version"]!=1:
        raise ValueError("unsupported context version")
    declared=context["ledger_sha256"]
    if not isinstance(declared,str) or not SHA_RE.fullmatch(declared):
        raise ValueError("ledger_sha256 must be lowercase SHA-256")
    if declared!=digest:
        return base_report(left,right,digest,"BLOCKED_LEDGER_MISMATCH",["ledger_sha256"])
    groups=context["groups"]
    if not isinstance(groups,dict):
        raise ValueError("groups must be an object")
    missing=[g for g in (left,right) if g not in groups]
    if missing:
        return base_report(left,right,digest,"BLOCKED_MISSING_CONTEXT",missing)
    for name in (left,right):
        declaration=groups[name]
        if not isinstance(declaration,dict):
            raise ValueError(f"{name}: group context must be an object")
        extra=set(declaration)-set(GROUP_FIELDS)
        if extra:
            raise ValueError(f"{name}: unexpected fields {sorted(extra)}")
    missing=[f"{g}.{field}" for g in (left,right) for field in GROUP_FIELDS
             if field not in groups[g] or groups[g][field] is None or groups[g][field]==""]
    if missing:
        return base_report(left,right,digest,"BLOCKED_MISSING_CONTEXT",missing)
    for name in (left,right):
        declaration=groups[name]
        for field in GROUP_FIELDS[:3]:
            identifier=declaration[field]
            if not isinstance(identifier,str) or not ID_RE.fullmatch(identifier):
                raise ValueError(f"{name}: {field} must be a nonempty, exact declared identifier")
        start=iso_date(declaration["window_start"],name,"window_start")
        end=iso_date(declaration["window_end_exclusive"],name,"window_end_exclusive")
        if end<=start:
            raise ValueError(f"{name}: reporting window must have positive duration")
    differing=[field for field in GROUP_FIELDS if groups[left][field]!=groups[right][field]]
    if differing:
        out=base_report(left,right,digest,"BLOCKED_INCOMPATIBLE_CONTEXT",differing)
        out["declaration_differences"]=[{"field":f,"left":groups[left][f],"right":groups[right][f]} for f in differing]
        return out
    # Run the existing independently tested arithmetic only for matching declarations.
    arithmetic=compare(read_rows(ledger_bytes),left,right)
    out=base_report(left,right,digest,"DECLARATIONS_MATCH",[])
    out["comparison"]=arithmetic
    if arithmetic["comparison_status"]=="undefined_known_eligible_denominator":
        out["status"]="BLOCKED_UNDEFINED_DENOMINATOR"
        out["blocked_reasons"]=["known_eligible_denominator"]
        out["comparison"]=None
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--context",type=Path,required=True)
    parser.add_argument("--left",required=True)
    parser.add_argument("--right",required=True)
    args=parser.parse_args()
    try:
        output=evaluate(args.input.read_bytes(),strict_json(args.context.read_text(encoding="utf-8")),args.left,args.right)
    except (ValueError,OSError,csv.Error,UnicodeError) as error:
        parser.exit(2,f"Invalid context or ledger: {error}\n")
    print(json.dumps(output,indent=2,sort_keys=True))
    if output["status"]!="DECLARATIONS_MATCH":
        sys.exit(1)

if __name__=="__main__":
    main()
