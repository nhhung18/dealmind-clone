"use client";

import React from "react";
import type { DocumentCatalog } from "./ProjectDocuments";
import { ScenarioTreeStudio } from "./scenario-editor/ScenarioTreeStudio";

/**
 * DealMind Scenario Studio - Modern Visual Tree Editor
 * Redesigned for Lead/Admin branching dialogue management
 */
export default function ScenarioStudio({
  catalog,
  loadError,
  initial,
}: {
  catalog: DocumentCatalog | null;
  loadError?: string;
  initial: { project?: string; documents?: string; on?: string };
}) {
  return (
    <ScenarioTreeStudio
      catalog={catalog}
      loadError={loadError}
      initial={initial}
    />
  );
}
