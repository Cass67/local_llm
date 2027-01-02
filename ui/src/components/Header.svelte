<script lang="ts">
	import { onMount } from "svelte";
	import { fetchClusters } from "../lib/api";
	import type { ClusterInfo } from "../lib/types";

	let currentRoute = $state(location.hash.replace("#", "") || "/architecture");
	let clusters = $state<ClusterInfo[]>([]);
	let opencodeUrl = $state("");
	let forgeUrl = $state("");
	let toolsOpen = $state(false);
	const active = $derived(clusters.find((c) => c.active));

	async function refresh() {
		try {
			clusters = (await fetchClusters()).clusters;
		} catch {
			clusters = [];
		}
	}

	async function loadAgentUrl() {
		try {
			const res = await fetch("/api/local-llm/agents");
			if (!res.ok) return;
			const data = await res.json();
			const oc = (data.agents ?? []).find((a: any) => a.id === "opencode");
			if (oc) {
				opencodeUrl = oc.url
					? new URL(oc.url, location.href).href
					: `${location.protocol}//${location.hostname}:${oc.port || 3002}/`;
			}
			const fg = (data.agents ?? []).find((a: any) => a.id === "forge");
			if (fg) {
				forgeUrl = fg.url
					? new URL(fg.url, location.href).href
					: `${location.protocol}//${location.hostname}:${fg.port || 3003}/`;
			}
		} catch {
			opencodeUrl = `${location.protocol}//${location.hostname}:3002/`;
		}
	}

	onMount(() => {
		function update() {
			currentRoute = location.hash.replace("#", "") || "/architecture";
			toolsOpen = false;
		}
		window.addEventListener("hashchange", update);
		refresh();
		loadAgentUrl();
		const timer = setInterval(refresh, 15000);
		return () => {
			window.removeEventListener("hashchange", update);
			clearInterval(timer);
		};
	});
</script>

<header>
	<a class="brand" href="#/status">local_llm</a>

	<nav class="primary">
		<a href="#/status" class:active={currentRoute === "/status"}>Dashboard</a>
		{#if opencodeUrl}
			<a href={opencodeUrl} target="_blank" rel="noreferrer">Code ↗</a>
		{/if}
		{#if forgeUrl}
			<a href={forgeUrl} target="_blank" rel="noreferrer">Forge ↗</a>
		{/if}
		<a href="#/models" class:active={currentRoute === "/models" || currentRoute === "/search"}>Models</a>
		<a href="#/profiles" class:active={currentRoute === "/profiles"}>Profiles</a>
		<a href="#/architecture" class:active={currentRoute === "/architecture" || currentRoute === "/"}>Clusters</a>
		<a href="#/benchmarks" class:active={currentRoute === "/benchmarks" || currentRoute === "/leaderboard"}>Benchmarks</a>
		<a href="#/logs" class:active={currentRoute === "/logs"}>Logs</a>
	</nav>

	<div class="right">
		{#if active?.active}
			<span class="pill" title="Active cluster">
				<span class="dot"></span>
				<span class="pill-model">{active.active.model}</span>
				<span class="pill-backend">{active.backend}</span>
			</span>
		{/if}

		<div class="menu-wrap">
			<button class="menu-btn" onclick={() => (toolsOpen = !toolsOpen)} aria-expanded={toolsOpen}>
				Tools ▾
			</button>
			{#if toolsOpen}
				<div class="dropdown">
					<a href="/chat/">Open WebUI (Chat)</a>
					{#if active?.backend === "maya"}
						<a href="/navi3">Navi3 Status</a>
					{:else if active?.backend === "strata"}
						<a href="/strata">Strata UI</a>
					{:else if active}
						<a href="/llama">llama.cpp UI</a>
					{/if}
					<a href="#/search">HF Search &amp; Install</a>
					<a href="/images">Images</a>
					<a href="/video">Video</a>
					<a href="/traces/" target="_blank" rel="noreferrer">Traces ↗</a>
					<a href="/metrics/" target="_blank" rel="noreferrer">Metrics ↗</a>
				</div>
			{/if}
		</div>
	</div>
</header>

<style>
	header {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.75rem 1.25rem;
		padding: 0.55rem 1rem;
		background: color-mix(in srgb, var(--bg-card), transparent 15%);
		backdrop-filter: blur(12px);
		-webkit-backdrop-filter: blur(12px);
		border-bottom: 1px solid var(--border);
		position: sticky;
		top: 0;
		z-index: 20;
	}
	.brand {
		font-size: 1.05rem;
		font-weight: 700;
		color: var(--text);
		text-decoration: none;
		letter-spacing: -0.01em;
	}
	nav.primary {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem;
		flex: 1;
	}
	nav.primary a {
		color: var(--text-muted);
		text-decoration: none;
		font-size: 0.88rem;
		padding: 0.3rem 0.6rem;
		border-radius: 6px;
		transition: background 0.12s, color 0.12s;
	}
	nav.primary a:hover {
		color: var(--text);
		background: color-mix(in srgb, var(--text), transparent 92%);
	}
	nav.primary a.active {
		color: var(--text);
		background: var(--accent33);
		font-weight: 600;
	}
	.right {
		display: flex;
		align-items: center;
		gap: 0.6rem;
	}
	.pill {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.22rem 0.55rem;
		border-radius: 999px;
		background: var(--bg);
		border: 1px solid var(--border);
		font-size: 0.78rem;
	}
	.dot {
		width: 7px;
		height: 7px;
		border-radius: 50%;
		background: var(--green);
	}
	.pill-model {
		color: var(--text);
		max-width: 180px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.pill-backend {
		color: var(--text-muted);
		font-family: ui-monospace, monospace;
		font-size: 0.72rem;
	}
	.menu-wrap { position: relative; }
	.menu-btn {
		background: var(--bg);
		color: var(--text);
		border: 1px solid var(--border);
		border-radius: 6px;
		padding: 0.3rem 0.65rem;
		font-size: 0.84rem;
		cursor: pointer;
	}
	.dropdown {
		position: absolute;
		right: 0;
		top: calc(100% + 6px);
		min-width: 190px;
		display: flex;
		flex-direction: column;
		padding: 0.3rem;
		background: var(--bg-card);
		border: 1px solid var(--border);
		border-radius: 8px;
		box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
		z-index: 30;
	}
	.dropdown a {
		color: var(--text-muted);
		text-decoration: none;
		font-size: 0.84rem;
		padding: 0.4rem 0.6rem;
		border-radius: 5px;
	}
	.dropdown a:hover {
		color: var(--text);
		background: var(--accent33);
	}
</style>
