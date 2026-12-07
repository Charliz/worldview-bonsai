import { BonsaiApp } from "@/components/bonsai/BonsaiApp";
import DemoPage from "./demo/page";

export default function Home() {
  return process.env.BONSAI_PAGES === "1" ? <DemoPage /> : <BonsaiApp />;
}
