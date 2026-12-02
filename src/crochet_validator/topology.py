from dataclasses import dataclass
from typing import Dict, List

from .validator import parse_ops


@dataclass(frozen=True)
class TopologyNode:
    id: str
    part_id: str
    round_number: int
    stitch: str
    sequence_index: int
    repeat_index: int
    anchor: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "part_id": self.part_id,
            "round_number": self.round_number,
            "stitch": self.stitch,
            "sequence_index": self.sequence_index,
            "repeat_index": self.repeat_index,
            "anchor": self.anchor,
        }


@dataclass(frozen=True)
class TopologyEdge:
    source: str
    target: str
    kind: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "source": self.source,
            "target": self.target,
            "kind": self.kind,
        }


@dataclass
class TopologyGraph:
    nodes: List[TopologyNode]
    edges: List[TopologyEdge]

    def to_dict(self) -> Dict[str, List[Dict[str, object]]]:
        return {
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
        }


def _expand_operations(ops: str) -> List[str]:
    expanded: List[str] = []
    steps = parse_ops(ops)
    if not steps:
        return expanded
    for stitch, count in steps:
        repetitions = max(count, 1)
        expanded.extend([stitch] * repetitions)
    return expanded


def build_topology_graph(pattern: Dict) -> TopologyGraph:
    """Build a directed stitch-level topology graph anchored to previous rounds."""
    nodes: List[TopologyNode] = []
    edges: List[TopologyEdge] = []

    parts = pattern.get("parts", [])
    for part_index, part in enumerate(parts):
        part_id = part.get("id", f"part_{part_index}")
        previous_round_nodes: List[TopologyNode] = []
        rounds = part.get("rounds", [])
        for round_index, round_entry in enumerate(rounds):
            round_number = round_entry.get("n", round_index + 1)
            expanded = _expand_operations(round_entry.get("ops", ""))
            round_nodes: List[TopologyNode] = []

            if not expanded and previous_round_nodes:
                placeholder_id = f"{part_id}-r{round_number}-placeholder"
                placeholder_node = TopologyNode(
                    id=placeholder_id,
                    part_id=part_id,
                    round_number=round_number,
                    stitch="placeholder",
                    sequence_index=0,
                    repeat_index=0,
                    anchor="previous_round",
                )
                round_nodes.append(placeholder_node)
            else:
                for sequence_index, stitch in enumerate(expanded):
                    node_id = f"{part_id}-r{round_number}-s{sequence_index}"
                    anchor = "previous_round" if previous_round_nodes else "start"
                    node = TopologyNode(
                        id=node_id,
                        part_id=part_id,
                        round_number=round_number,
                        stitch=stitch,
                        sequence_index=sequence_index,
                        repeat_index=0,
                        anchor=anchor,
                    )
                    round_nodes.append(node)

            for idx in range(len(round_nodes) - 1):
                edges.append(
                    TopologyEdge(
                        source=round_nodes[idx].id,
                        target=round_nodes[idx + 1].id,
                        kind="sequence",
                    )
                )

            if previous_round_nodes and round_nodes:
                for idx, node in enumerate(round_nodes):
                    anchor_node = previous_round_nodes[idx % len(previous_round_nodes)]
                    edges.append(
                        TopologyEdge(
                            source=anchor_node.id,
                            target=node.id,
                            kind="anchor",
                        )
                    )

            nodes.extend(round_nodes)
            if round_nodes:
                previous_round_nodes = round_nodes

    return TopologyGraph(nodes=nodes, edges=edges)
