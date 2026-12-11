export type AvatarName =
  | "Maya"
  | "Amara"
  | "Chloe"
  | "Leo"
  | "Kai"
  | "Julian"
  | "Malik";

export type PersonalityName =
  | "The Hype Friend"
  | "The Strict Taskmaster"
  | "The Cozy Companion"
  | "The Flatterer";

export const avatarOrder: AvatarName[] = [
  "Maya",
  "Amara",
  "Chloe",
  "Leo",
  "Kai",
  "Julian",
  "Malik",
];

export const personalityOptions: {
  id: PersonalityName;
  title: string;
  reaction: string;
  expression: string;
}[] = [
  {
    id: "The Hype Friend",
    title: "The Hype Friend",
    reaction: "Yesss! That print spell worked perfectly!",
    expression: "/assets/expression/ZyfoHappyface.jpg",
  },
  {
    id: "The Strict Taskmaster",
    title: "The Strict Taskmaster",
    reaction: "Correct. The output is clean and the gate opens.",
    expression: "/assets/expression/ZyfoThinkingface.jpg",
  },
  {
    id: "The Cozy Companion",
    title: "The Cozy Companion",
    reaction: "Nice work, coder. Your first spell landed exactly where it should.",
    expression: "/assets/expression/zyfoExcitedface.jpg",
  },
  {
    id: "The Flatterer",
    title: "The Flatterer",
    reaction: "Magnificent! Even the console is impressed by your brilliance.",
    expression: "/assets/expression/ZyfoHappyface.jpg",
  },
];

export const avatarAssets: Record<AvatarName, string> = {
  Maya: "/assets/users/Maya.webp",
  Amara: "/assets/users/Amara.webp",
  Chloe: "/assets/users/Chloe.webp",
  Leo: "/assets/users/LEO.webp",
  Kai: "/assets/users/Kai.webp",
  Julian: "/assets/users/Julian.webp",
  Malik: "/assets/users/Malik.webp",
};

export const zyfoAssets = {
  front: "/assets/views/Zyfo Front-image.jpg",
  happy: "/assets/expression/ZyfoHappyface.jpg",
  sad: "/assets/expression/ZyfoSadface.jpg",
  surprised: "/assets/expression/ZyfoSurprisedface.jpg",
  thinking: "/assets/expression/ZyfoThinkingface.jpg",
  excited: "/assets/expression/zyfoExcitedface.jpg",
  waving: "/assets/actions/ZyfoWaving.jpg",
};
