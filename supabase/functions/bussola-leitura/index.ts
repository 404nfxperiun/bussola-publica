// Consulta pública de leitura. Só publica os indicadores agregados do Ouro.
Deno.serve(async (req: Request) => {
  if (req.method !== "GET" && req.method !== "HEAD") {
    return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  }

  const url = Deno.env.get("SUPABASE_URL");
  const anon = Deno.env.get("SUPABASE_ANON_KEY");
  if (!url || !anon) {
    return Response.json({ erro: "Leitura indisponível." }, { status: 503 });
  }

  const endpoint = new URL("/rest/v1/bussola_leitura", url);
  endpoint.searchParams.set("order", "dia.asc");
  const res = await fetch(endpoint, { headers: { apikey: anon, "Accept-Profile": "public" } });
  if (!res.ok) {
    return Response.json({ erro: "Leitura indisponível." }, { status: 503 });
  }
  const dias = await res.json();
  if (!dias.length) {
    return Response.json({ erro: "Nenhuma carga foi publicada." }, { status: 404 });
  }

  const { inicio, fim, deputados, partidos, publicado_em } = dias[0];
  const indicadores = dias.map(
    ({ dia, proposicoes, votacoes, despesas, valor_documentos }) => ({
      dia, proposicoes, votacoes, despesas, valor_documentos,
    }),
  );
  const body = {
    projeto: "Bússola Pública",
    inicio,
    fim,
    publicado_em,
    dias: indicadores.length,
    deputados,
    partidos,
    indicadores,
  };
  return new Response(req.method === "HEAD" ? null : JSON.stringify(body, null, 2), {
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "public, max-age=60",
      "X-Content-Type-Options": "nosniff",
    },
  });
});


