import { createClient } from 'genlayer-js';
import { localnet, studionet, testnetAsimov, testnetBradbury } from 'genlayer-js/chains';
import { TransactionStatus } from 'genlayer-js/types';

interface EthereumProvider {
  request: (args: { method: string; params?: unknown[] }) => Promise<unknown>;
  on?: (event: string, handler: (...args: unknown[]) => void) => void;
  removeListener?: (event: string, handler: (...args: unknown[]) => void) => void;
}

declare global {
  interface Window {
    ethereum?: EthereumProvider;
  }
}

const chainByName = {
  localnet,
  studionet,
  testnetAsimov,
  testnetBradbury,
};

const chainName = import.meta.env.VITE_GENLAYER_CHAIN?.trim() as keyof typeof chainByName;
const resolvedChainName = chainByName[chainName] ? chainName : 'localnet';

export const readClient = createClient({
  chain: chainByName[resolvedChainName] ?? localnet,
});

let walletAddress = '';
let writeClient: ReturnType<typeof createClient> | null = null;

function createWalletClient(address: string): ReturnType<typeof createClient> {
  if (!window.ethereum) {
    throw new Error('No browser wallet found. Install MetaMask or another EIP-1193 wallet.');
  }

  return createClient({
    chain: chainByName[resolvedChainName] ?? localnet,
    account: address as `0x${string}`,
    provider: window.ethereum,
  });
}

export function getContractAddress(): string {
  return import.meta.env.VITE_CONTRACT_ADDRESS?.trim() ?? '';
}

export function getChainName(): keyof typeof chainByName {
  return resolvedChainName;
}

export function getWalletAddress(): string {
  return walletAddress;
}

export async function restoreWallet(): Promise<string> {
  if (!window.ethereum) {
    return '';
  }

  const accounts = await window.ethereum.request({ method: 'eth_accounts' });
  const [address] = accounts as string[];

  if (!address) {
    walletAddress = '';
    writeClient = null;
    return '';
  }

  walletAddress = address;
  writeClient = createWalletClient(address);
  return walletAddress;
}

export async function connectWallet(): Promise<string> {
  if (!window.ethereum) {
    throw new Error('No browser wallet found. Install MetaMask or another EIP-1193 wallet.');
  }

  const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
  const [address] = accounts as string[];

  if (!address) {
    throw new Error('No wallet account selected.');
  }

  walletAddress = address;
  writeClient = createWalletClient(address);

  await writeClient.connect(resolvedChainName as never);

  return walletAddress;
}

export async function disconnectWallet(): Promise<void> {
  if (window.ethereum) {
    try {
      await window.ethereum.request({
        method: 'wallet_revokePermissions',
        params: [{ eth_accounts: {} }],
      });
    } catch {
      // Some wallets do not support programmatic disconnect. Clearing local state is still useful.
    }
  }

  walletAddress = '';
  writeClient = null;
}

export function onWalletAccountsChanged(handler: (address: string) => void): () => void {
  if (!window.ethereum?.on) {
    return () => undefined;
  }

  const listener = (...args: unknown[]) => {
    const accounts = (args[0] as string[]) ?? [];
    const [address] = accounts;
    walletAddress = address ?? '';
    writeClient = walletAddress ? createWalletClient(walletAddress) : null;
    handler(walletAddress);
  };

  window.ethereum.on('accountsChanged', listener);

  return () => {
    window.ethereum?.removeListener?.('accountsChanged', listener);
  };
}

export async function readMarket<T = unknown>(functionName: string, args: unknown[] = []): Promise<T> {
  const address = getContractAddress();
  if (!address) {
    throw new Error('Add VITE_CONTRACT_ADDRESS to app/.env after deploying the contract.');
  }

  return readClient.readContract({
    address,
    functionName,
    args,
  } as never) as Promise<T>;
}

export function parseGenAmount(amount: string): bigint {
  const trimmed = amount.trim();
  if (!/^\d+(\.\d{0,18})?$/.test(trimmed)) {
    throw new Error('Escrow amount must be a valid GEN amount.');
  }

  const [whole, fraction = ''] = trimmed.split('.');
  return BigInt(whole) * 10n ** 18n + BigInt(fraction.padEnd(18, '0'));
}

export function formatWeiAmount(amount: string | bigint): string {
  const wei = typeof amount === 'bigint' ? amount : BigInt(amount || '0');
  const whole = wei / 10n ** 18n;
  const fraction = (wei % 10n ** 18n).toString().padStart(18, '0').replace(/0+$/, '');
  return fraction ? `${whole}.${fraction} GEN` : `${whole} GEN`;
}

export async function writeMarket(functionName: string, args: unknown[] = [], value: bigint = 0n): Promise<string> {
  const address = getContractAddress();
  if (!address) {
    throw new Error('Add VITE_CONTRACT_ADDRESS to app/.env after deploying the contract.');
  }
  if (!writeClient || !walletAddress) {
    throw new Error('Connect your wallet before sending a transaction.');
  }

  await writeClient.connect(resolvedChainName as never);

  const hash = await writeClient.writeContract({
    address,
    functionName,
    args,
    value,
  } as never);

  const waitStatus = import.meta.env.VITE_WAIT_FOR_FINALITY === 'true' ? TransactionStatus.FINALIZED : TransactionStatus.ACCEPTED;

  try {
    await readClient.waitForTransactionReceipt({
      hash,
      status: waitStatus,
    } as never);
  } catch (error) {
    if (waitStatus === TransactionStatus.FINALIZED && error instanceof Error && error.message.includes('current status: 5')) {
      return String(hash);
    }

    throw error;
  }

  return String(hash);
}
