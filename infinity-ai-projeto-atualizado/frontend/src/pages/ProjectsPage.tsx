import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { VersionBadge } from "../components/Badges";
import { InfinityParticles } from "../components/InfinityParticles";
import { usePolling } from "../hooks/usePolling";
import { api } from "../services/api";

export function ProjectsPage() {
  const { data: projects, error, refresh } = usePolling(api.listProjects, () => false, []);
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [err, setErr] = useState("");

  const create = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await api.createProject(name, desc);
      setName("");
      setDesc("");
      setErr("");
      refresh();
    } catch (x) {
      setErr((x as Error).message);
    }
  };

  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <h1>Seu código, além dos limites.</h1>
          <p className="lead">Envie um ZIP. A Infinity analisa, aponta o que importa e só altera o que você aprovar.</p>
          <form className="create" onSubmit={create}>
            <input placeholder="Nome do projeto" aria-label="Nome do projeto" value={name}
              onChange={(e) => setName(e.target.value)} maxLength={120} />
            <input placeholder="Descrição (opcional)" aria-label="Descrição" value={desc}
              onChange={(e) => setDesc(e.target.value)} maxLength={500} />
            <button className="btn primary" disabled={!name.trim()}>Criar projeto</button>
          </form>
          {(err || error) && <p className="error">{err || error}</p>}
        </div>
        <div className="hero-art"><InfinityParticles /></div>
      </section>
      <h2 className="section-title">Projetos</h2>
      <div className="ledger">
        {projects?.map((p) => (
          <Link key={p.id} to={`/projects/${p.id}`} className="card project">
            <h3>{p.name}</h3>
            <p className="muted">{p.description || "Sem descrição"}</p>
            <footer>
              <span>{p.version_count === 0 ? "Sem versões" : `${p.version_count} ${p.version_count === 1 ? "versão" : "versões"}`}</span>
              {p.latest_version && <VersionBadge s={p.latest_version.status} />}
            </footer>
          </Link>
        ))}
        {projects?.length === 0 && <p className="muted empty">Nenhum projeto ainda. Dê um nome ao primeiro acima e envie um ZIP para a análise começar.</p>}
      </div>
    </>
  );
}
