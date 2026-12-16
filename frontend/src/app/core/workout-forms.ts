import { Exercise, ExercisePackForm } from "../models/models";

export const workoutCategories = [
  "Full body",
  "Legs",
  "Upper body",
  "Chest & triceps",
  "Back & biceps",
  "Shoulders & abs",
  "Cardio",
  "Mobility",
];

export function emptyExercise(): Exercise {
  return {
    name: "",
    demo_key: "",
    sets: 3,
    reps: "10–12",
    rest_seconds: 60,
    instructions: "",
  };
}

export function emptyPackForm(): ExercisePackForm {
  return {
    title: "",
    category: "Full body",
    duration_minutes: 50,
    notes: "",
    exercises: [emptyExercise()],
  };
}

export function packForm(pack: ExercisePackForm): ExercisePackForm {
  return {
    title: pack.title,
    category: pack.category,
    duration_minutes: pack.duration_minutes,
    notes: pack.notes,
    exercises: pack.exercises.map((exercise) => ({
      name: exercise.name,
      demo_key: exercise.demo_key || "",
      sets: exercise.sets,
      reps: exercise.reps,
      rest_seconds: exercise.rest_seconds,
      instructions: exercise.instructions,
    })),
  };
}
