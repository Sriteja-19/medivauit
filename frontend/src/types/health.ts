export type Health = {
  status: "healthy";
  service: "medivault-backend";
  version: string;
  environment: "development" | "test" | "production";
};
