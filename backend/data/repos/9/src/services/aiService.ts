import { GoogleGenAI } from "@google/genai";

const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });

export const analyzeCodebase = async (prompt: string, context: string) => {
  try {
    const response = await ai.models.generateContent({
      model: "gemini-3-flash-preview",
      contents: `Context: ${context}\n\nQuestion: ${prompt}`,
      config: {
        systemInstruction: "You are an expert software architect. Analyze the provided codebase context and answer questions accurately. Be concise but thorough.",
      },
    });
    return response.text;
  } catch (error) {
    console.error("AI Analysis Error:", error);
    return "Sorry, I encountered an error while analyzing the code.";
  }
};
