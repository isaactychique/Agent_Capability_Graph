# Local RDF graph explorer

## Launch from the repository root

Generate the HTML snapshot, then serve only the visualization directory:

```bash
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Open **http://127.0.0.1:8000/graph.html** in the browser. Keep the terminal
running while using the viewer. Stop the server with **Ctrl+C**.
The server command is deliberately on one line for reliable copy/paste.

This launch method was confirmed working by the user. HTTP 200 for `/graph.html`
means the file was served successfully. A 404 for `/favicon.ico` is harmless:
the browser requested an optional icon which the viewer does not provide.
Opening `/` may show a file listing; use `/graph.html` to open the explorer.
If port 8000 is occupied, choose 8001 and change the browser URL accordingly.
For a remote VS Code/WSL setup, forward the chosen port if necessary.

The export is self-contained and can also be opened directly as a local HTML
file when the browser/environment allows it. No external JavaScript, CDN or
Python web framework is required. External source links contact their websites
only when opened.

## What to explore

1. Start with Brave Search, selected by default when present.
2. Follow the arrows from the MCP server to its tools and capabilities.
3. Click a capability to inspect the assertions, quotes, status and source links.
4. Use **Focus this resource** to explore resources sharing that capability.
5. Search for `pdf` and select the Skill to inspect its capabilities.
6. Enable **Show evidence sources** or filter assertion status.

Colors distinguish servers, tools, Skills, capabilities and source documents.
Arrow tooltips identify relationships. Nodes can be focused with the keyboard
and activated with Enter/Space. Zoom controls enlarge the scrollable diagram.

## Scope and limits

This is a focused projection of the RDF, not a rendering of every triple.
It shows server/tool relations, capability assertions and their sources; literal
properties are displayed in the detail panel. Generic metadata observation nodes,
repository-license statements and the ontology hierarchy are not drawn.

The header displays the full input triple count and exported capability assertion
count, not the number of visible nodes. The snapshot records the RDF SHA-256 and
export time. It does not query SQLite or call an LLM.

To keep broad views readable, a capability focus shows at most 70 resource
owners and the sources option shows at most 35 source nodes. Truncation is stated
in the view. Search can locate a specific resource outside that displayed subset.
Derived server assertions link to supporting tool assertions in the details.
No quote is invented when a derived assertion lacks its own quotation.

Candidate status and source quotations do not prove semantic correctness or
runtime tool availability. An empty reviewed filter is expected when no human
review has been recorded. Node positions do not encode confidence.

## Refresh and share

After changing the graph, export again:

```bash
.venv/bin/python pipeline.py run
.venv/bin/python pipeline.py visualize
```

An already opened HTML file remains a snapshot; reload it after regenerating.
A custom output is supported:

```bash
.venv/bin/python pipeline.py visualize --output /tmp/acg-explorer.html
```

The HTML embeds labels, descriptions, literal properties, quotations and source
URLs from the input graph. Treat a shared copy as a data export. The generated
viewer is ignored by Git by default; implementation files remain versioned.
The user confirmed browser access using the local HTTP server; exhaustive
interaction and accessibility QA has not been performed.
