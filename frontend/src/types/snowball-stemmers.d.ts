declare module "snowball-stemmers" {
  export interface Stemmer {
    stem(word: string): string;
  }

  export function newStemmer(algorithm: string): Stemmer;
  export const algorithms: string[];

  const snowballDefault: {
    newStemmer: (algorithm: string) => Stemmer;
    algorithms: string[];
  };
  export default snowballDefault;
}
