/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_CONTRACT_ADDRESS: string;
  readonly VITE_GENLAYER_CHAIN: string;
  readonly VITE_WAIT_FOR_FINALITY: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
