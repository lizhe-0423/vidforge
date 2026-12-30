import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, X } from 'lucide-react';
import { useEffect, useState } from 'react';

import { adminApi } from '../api/client';
import type { DictionaryConfig } from '../types/admin';

interface DictionariesPageProps {
  dictionaries?: DictionaryConfig;
  onNotify: (msg: string) => void;
}

export function DictionariesPage({ dictionaries, onNotify }: DictionariesPageProps) {
  const queryClient = useQueryClient();
  const [categories, setCategories] = useState<string[]>([]);
  const [languages, setLanguages] = useState<string[]>(['中文', 'English']);
  const [newCategory, setNewCategory] = useState('');
  const [newLanguage, setNewLanguage] = useState('');

  useEffect(() => {
    if (dictionaries) {
      setCategories(dictionaries.asset_categories);
      setLanguages(dictionaries.languages);
    }
  }, [dictionaries]);

  const saveMutation = useMutation({
    mutationFn: adminApi.updateDictionaries,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-dictionaries'] });
      onNotify('字典配置已同步至前台');
    },
    onError: (err: Error) => onNotify(err.message),
  });

  const addCategory = () => {
    const val = newCategory.trim();
    if (!val || categories.includes(val)) return;
    const next = [...categories, val];
    setCategories(next);
    setNewCategory('');
    saveMutation.mutate({ asset_categories: next, languages });
  };

  const removeCategory = (item: string) => {
    const next = categories.filter((c) => c !== item);
    setCategories(next);
    saveMutation.mutate({ asset_categories: next, languages });
  };

  const addLanguage = () => {
    const val = newLanguage.trim();
    if (!val || languages.includes(val)) return;
    const next = [...languages, val];
    setLanguages(next);
    setNewLanguage('');
    saveMutation.mutate({ asset_categories: categories, languages: next });
  };

  const removeLanguage = (item: string) => {
    if (languages.length <= 1) {
      onNotify('至少保留一种可用语种');
      return;
    }
    const next = languages.filter((l) => l !== item);
    setLanguages(next);
    saveMutation.mutate({ asset_categories: categories, languages: next });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-[18px] font-semibold text-[#1D1D1F]">分类字典管理</h1>
        <p className="text-[12px] text-[#6E6E73] mt-0.5">
          按实际业务动态配置素材分类与可用语种，不写死在系统代码内
        </p>
      </div>

      {/* 素材分类 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4">
        <div>
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">素材分类标签</h2>
          <p className="text-[12px] text-[#8E8E93] mt-0.5">
            留空时前台素材库展示自由输入框；添加选项后前台自动展示下拉选择
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {categories.map((cat) => (
            <span
              key={cat}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#FFF4ED] text-[#EA580C] border border-[#FED7AA] text-[12px] font-medium"
            >
              <span>{cat}</span>
              <button
                type="button"
                onClick={() => removeCategory(cat)}
                className="hover:text-[#9A3412] cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </span>
          ))}
          {categories.length === 0 && (
            <span className="text-[12px] text-[#8E8E93]">当前未配置固定分类，前台支持自由输入</span>
          )}
        </div>

        <div className="flex items-center gap-2 max-w-[360px]">
          <input
            value={newCategory}
            onChange={(e) => setNewCategory(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addCategory()}
            placeholder="输入新分类名称"
            className="flex-1 h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          />
          <button
            type="button"
            onClick={addCategory}
            className="h-9 px-3.5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>添加</span>
          </button>
        </div>
      </div>

      {/* 语种列表 */}
      <div className="rounded-[20px] bg-white border border-black/[0.06] p-5 space-y-4">
        <div>
          <h2 className="text-[14px] font-semibold text-[#1D1D1F]">输出语种列表</h2>
          <p className="text-[12px] text-[#8E8E93] mt-0.5">控制前台视频工坊支持切换的口播与字幕语种</p>
        </div>

        <div className="flex flex-wrap gap-2">
          {languages.map((lang) => (
            <span
              key={lang}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#F8F8FB] text-[#1D1D1F] border border-black/[0.08] text-[12px] font-medium"
            >
              <span>{lang}</span>
              <button
                type="button"
                onClick={() => removeLanguage(lang)}
                className="text-[#8E8E93] hover:text-red-600 cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </span>
          ))}
        </div>

        <div className="flex items-center gap-2 max-w-[360px]">
          <input
            value={newLanguage}
            onChange={(e) => setNewLanguage(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addLanguage()}
            placeholder="输入语种名称"
            className="flex-1 h-9 px-3 rounded-xl bg-[#F8F8FB] border border-black/[0.08] text-[12px] outline-none focus:border-[#F97316]"
          />
          <button
            type="button"
            onClick={addLanguage}
            className="h-9 px-3.5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[12px] font-medium inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>添加</span>
          </button>
        </div>
      </div>
    </div>
  );
}
