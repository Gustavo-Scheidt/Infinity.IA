import { useParams } from "react-router-dom";
import { VersionView } from "../features/versions/VersionView";

export function VersionPage() {
  return <VersionView id={Number(useParams().id)} />;
}
