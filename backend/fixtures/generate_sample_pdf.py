"""
Utility to create a reproducible sample MAKAUT academic PDF (Data Structures & Algorithms)
for local testing and fixture verification.
"""
from pathlib import Path

import pymupdf


def create_sample_makaut_pdf(output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()

    page1 = doc.new_page()
    page1.insert_text(
        (72, 72),
        (
            "MAKAUT B.Tech CSE Semester 3 - PCC-CS301: Data Structures and Algorithms\n\n"
            "Module 1: AVL Trees (Height-Balanced Binary Search Trees)\n\n"
            "An AVL tree (named after Adelson-Velsky and Landis) is a self-balancing Binary Search Tree "
            "in which the balance factor of every node is -1, 0, or +1.\n"
            "Balance Factor (BF) = Height(Left Subtree) - Height(Right Subtree).\n\n"
            "When an insertion or deletion violates the balance factor property, rotations restore balance:\n"
            "1. LL Rotation (Right Rotation): Applied when a node is inserted into the left subtree of the left child.\n"
            "2. RR Rotation (Left Rotation): Applied when a node is inserted into the right subtree of the right child.\n"
            "3. LR Rotation (Left-Right Double Rotation): Left rotation on left child followed by right rotation on root.\n"
            "4. RL Rotation (Right-Left Double Rotation): Right rotation on right child followed by left rotation on root.\n\n"
            "Time Complexity: Search, Insertion, and Deletion all run in O(log n) worst-case time."
        ),
        fontsize=11,
    )

    page2 = doc.new_page()
    page2.insert_text(
        (72, 72),
        (
            "Module 2: Graph Traversal and Minimum Spanning Trees\n\n"
            "Breadth-First Search (BFS) uses a Queue (FIFO) and explores vertices level by level in O(V + E) time.\n"
            "Depth-First Search (DFS) uses a Stack (or recursion) and explores as far as possible along each branch in O(V + E) time.\n\n"
            "Kruskal's Algorithm builds a Minimum Spanning Tree (MST) by sorting edges by non-decreasing weight and "
            "using Disjoint Set Union (Union-Find) to avoid cycles. Time complexity: O(E log E).\n"
            "Prim's Algorithm grows the MST from a starting vertex using a min-priority queue in O(E log V) time.\n\n"
            "Dijkstra's Shortest Path Algorithm finds shortest paths from a single source in graphs with non-negative edge weights."
        ),
        fontsize=11,
    )

    doc.save(str(output_path))
    doc.close()
    return output_path


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "sample_makaut_dsa.pdf"
    create_sample_makaut_pdf(target)
    print(f"Created sample PDF at {target}")
