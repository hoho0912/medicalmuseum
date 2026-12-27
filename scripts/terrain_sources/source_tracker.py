#!/usr/bin/env python3
"""실측 격자 차분(|ΔH|>0.01m) 및 결정론적 셀 해시 기반 사료 원장 기록기."""
import hashlib
import json
import numpy as np

ZONES = (
    "본관 터",
    "북쪽 병동 터",
    "남서쪽 외래본관 터",
    "남쪽 앞마당·진입로·둑",
    "남서쪽 둔덕",
    "북쪽 언덕",
    "그 밖의 병원 터",
)
CRITERIA = ("지형도", "도면", "사진", "촬영 위치")


def compute_build_provenance_digest(records, period_cells_sha256):
    """원장 레코드 배열 핵심 필드와 시기별 셀 해시 사전을 묶은 결정론적 무결성 SHA-256."""
    compact_recs = [
        [
            str(r.get("source_id") or ""),
            str(r.get("period") or ""),
            str(r.get("zone") or ""),
            str(r.get("criterion") or ""),
            str(r.get("how") or ""),
            str(r.get("role") or ""),
            int(r.get("cells_affected") or 0),
            round(float(r.get("mean_abs_delta_m") or 0.0), 4),
            round(float(r.get("max_abs_delta_m") or 0.0), 4),
            str(r.get("step_delta_sha256") or ""),
            bool(r.get("revert_to_now", False)),
        ]
        for r in records
    ]
    payload = {
        "period_cells_sha256": {str(k): str(v) for k, v in sorted((period_cells_sha256 or {}).items())},
        "records": compact_recs,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class SourceTracker:
    """실측 격자 차분(|ΔH|>0.01m) 기반 사료 원장 기록기 (높이 생성 대 모양/검증/바탕참조 분리)."""

    def __init__(self, zone_masks):
        self.zone_masks = zone_masks
        self.records = []
        self.unused_records = []
        self._height_cells_by_period_zone = {}

    def record_height(
        self,
        source_id,
        period,
        criterion,
        source_label,
        of_period,
        H_before,
        H_after,
        in_site,
        assumption="",
        zones=None,
        role="height_generation",
        delta_basis="step_diff",
        tol_m=0.01,
        revert_to_now=False,
    ):
        """실제 격자 표고 변화(|H_after - H_before| > 0.01m)가 발생한 칸만 '높이' 사료로 기록한다."""
        if H_before is None or H_after is None:
            raise ValueError(f"how='높이' 사료({source_id})는 H_before·H_after 실측 차분이 필요합니다.")
        if role == "base_dem" or delta_basis == "datum_0m":
            raise ValueError(f"바탕 DEM 표고 자체({source_id})는 how='높이' 변화량으로 기록할 수 없습니다.")
        signed_diff = H_after - H_before
        delta = np.abs(signed_diff)
        changed = in_site & (delta > tol_m)
        nz, nx = H_after.shape

        zone_counts = {}
        for z in ZONES:
            cnt = int(np.sum(changed & self.zone_masks[z]))
            if cnt > 0:
                zone_counts[z] = cnt

        target_zones = zones or [z for z in ZONES if z in zone_counts]
        added = 0
        for z in target_zones:
            zm = self.zone_masks[z]
            m_z = changed & zm
            cnt = int(np.sum(m_z))
            if cnt <= 0:
                continue
            vals = delta[m_z]
            izs, ixs = np.where(m_z)
            pairs = sorted(
                ([int(iz * nx + ix), round(float(signed_diff[iz, ix]), 3)] for iz, ix in zip(izs, ixs)),
                key=lambda x: x[0],
            )
            step_sha = hashlib.sha256(
                json.dumps(pairs, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            self._height_cells_by_period_zone.setdefault((period, z), set()).update(p[0] for p in pairs)

            rec = {
                "source_id": source_id,
                "period": period,
                "zone": z,
                "criterion": criterion,
                "source": source_label,
                "of_period": bool(of_period),
                "how": "높이",
                "role": role,
                "delta_basis": delta_basis,
                "revert_to_now": bool(revert_to_now),
                "cells_affected": cnt,
                "cells_affected_height": cnt,
                "mean_abs_delta_m": round(float(np.mean(vals)), 4),
                "max_abs_delta_m": round(float(np.max(vals)), 4),
                "zone_cells": {z: cnt},
                "step_delta_sha256": step_sha,
            }
            if assumption:
                rec["assumption"] = assumption
            self.records.append(rec)
            added += 1
        return added

    def record_verification(
        self,
        source_id,
        period,
        criterion,
        source_label,
        of_period,
        verified_mask,
        in_site,
        assumption="",
        zones=None,
        role="verification",
    ):
        """격자 표고를 바꾸지 않고 광선·배수·카메라 위치 검증 또는 바탕 참조를 수행한 사료를 '모양'으로 기록한다."""
        m_all = in_site & verified_mask
        target_zones = zones or [z for z in ZONES if int(np.sum(m_all & self.zone_masks[z])) > 0]
        added = 0
        for z in target_zones:
            cnt = int(np.sum(m_all & self.zone_masks[z]))
            if cnt <= 0:
                continue
            rec = {
                "source_id": source_id,
                "period": period,
                "zone": z,
                "criterion": criterion,
                "source": source_label,
                "of_period": bool(of_period),
                "how": "모양",
                "role": role,
                "cells_affected": cnt,
                "cells_affected_height": 0,
                "verified_cells": cnt,
                "mean_abs_delta_m": 0.0,
                "max_abs_delta_m": 0.0,
                "zone_cells": {z: cnt},
            }
            if assumption:
                rec["assumption"] = assumption
            self.records.append(rec)
            added += 1
        return added

    def record_unused(self, period, criterion, zone, why, where, set_by="자료"):
        self.unused_records.append({
            "period": period,
            "zone": zone,
            "criterion": criterion,
            "why": why,
            "set_by": set_by,
            "where": where,
        })

    def update_source_label(self, source_id, period, new_label):
        """최종 후처리 격자 실측값으로 원장 source 문구를 사후 갱신한다."""
        updated = 0
        for r in self.records:
            if r.get("source_id") == source_id and r.get("period") == period:
                r["source"] = new_label
                updated += 1
        return updated

    def union_patched_cells_summary(self):
        out = {}
        for (period, z), cset in sorted(self._height_cells_by_period_zone.items()):
            sc = sorted(cset)
            out.setdefault(period, {})[z] = {
                "count": len(sc),
                "cells_sha256": hashlib.sha256(
                    json.dumps(sc, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
            }
        return out

    def compile_period_criteria(self, period):
        how_rank = {"높이": 3, "모양": 2, "있음": 1}
        crit_out = {}
        for c in CRITERIA:
            by_zone = {}
            for r in self.records:
                if r["period"] != period or r["criterion"] != c:
                    continue
                z = r["zone"]
                tag = f"[{r['source_id']}] {r['source']}"
                if z not in by_zone:
                    by_zone[z] = {
                        "sources": [tag],
                        "of_period": r["of_period"],
                        "how": r["how"],
                        "assumptions": [r["assumption"]] if r.get("assumption") else [],
                        "source_ids": [r["source_id"]],
                    }
                else:
                    bz = by_zone[z]
                    if tag not in bz["sources"]:
                        bz["sources"].append(tag)
                    if r["source_id"] not in bz["source_ids"]:
                        bz["source_ids"].append(r["source_id"])
                    if how_rank[r["how"]] > how_rank[bz["how"]]:
                        bz["how"] = r["how"]
                        bz["of_period"] = r["of_period"]
                    elif r["how"] == bz["how"] and r["of_period"]:
                        bz["of_period"] = True
                    if r.get("assumption") and r["assumption"] not in bz["assumptions"]:
                        bz["assumptions"].append(r["assumption"])
            used_list = []
            for z in ZONES:
                if z in by_zone:
                    bz = by_zone[z]
                    item = {
                        "zone": z,
                        "source": " + ".join(bz["sources"]),
                        "source_ids": list(bz["source_ids"]),
                        "of_period": bz["of_period"],
                        "how": bz["how"],
                    }
                    if not bz["of_period"]:
                        item["assumption"] = " / ".join(bz["assumptions"]) if bz["assumptions"] else "인접 시기 실측 사료를 연속 지반 가정으로 적용함"
                    elif bz["assumptions"]:
                        item["assumption"] = " / ".join(bz["assumptions"])
                    used_list.append(item)
            unused_list = [
                {"zone": u["zone"], "why": u["why"], "set_by": u["set_by"], "where": u["where"]}
                for u in self.unused_records
                if u["period"] == period and u["criterion"] == c and u["zone"] not in by_zone
            ]
            crit_out[c] = {"used": used_list, "unused": unused_list}
        return crit_out

    def compile_period_basis(self, period):
        seen = []
        for r in self.records:
            if r["period"] != period:
                continue
            if r.get("role") in ("verification", "base_reference"):
                tag = f"{r['source_id']}({r['zone']}:모양·검증 {r.get('verified_cells', r['cells_affected'])}칸)"
            else:
                tag = f"{r['source_id']}({r['zone']}:높이 {r['cells_affected']}칸, Δ평균 {r['mean_abs_delta_m']:.2f}m)"
            if tag not in seen:
                seen.append(tag)
        return "실행 사료 원장(terrain_sources_used.json) 자동 생성: " + " · ".join(seen)
