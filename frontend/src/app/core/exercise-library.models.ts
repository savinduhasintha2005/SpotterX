export interface LibraryExercise {
  id: string;
  name: string;
  aliases: string[];
  category: string;
  equipment: string;
  primary: string;
  secondary: string[];
  instructions: string[];
  motionId: string | null;
  poster: string | null;
  animation: string | null;
  mediaAttribution: string;
  source: string;
  sourceUrl: string;
  license: string;
}

export interface ExerciseLibrary {
  version: number;
  generatedAt: string;
  metadataSource: {
    name: string;
    revision: string;
    sha256: string;
    exerciseCount: number;
    license: string;
    url: string;
  };
  legacyKeys: Record<string, string>;
  exercises: LibraryExercise[];
}

export function normalizeExerciseName(name: string): string {
  return name
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[\s\p{Pd}_]+/gu, " ")
    .trim();
}
